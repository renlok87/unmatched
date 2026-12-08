#include "S08GraphqlWs.h"
#include "CoreMinimal.h"
#include "S08Contracts.h"
#include "S08TraceLog.h"
#include "WebSocketsModule.h"
#include "Async/Async.h"
#include "Dom/JsonObject.h"
#include "HAL/PlatformMisc.h"
#include "Misc/ConfigCacheIni.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#if PLATFORM_WINDOWS
#include <stdlib.h>
#endif

static const TCHAR* GQLWsQuery =
    TEXT("subscription G($gameId: String!, $since: Float) { gameStateUpdated(gameId: $gameId, since: $since) {")
    TEXT(" gameId sequenceNumber phase turnCount currentTurnPlayerId")
    TEXT(" players fighters handZones discardPiles boardState metadata } }");

namespace {
using FS08WsAlive = TWeakPtr<bool, ESPMode::ThreadSafe>;

/** A socket callback's body: on the game thread at once (where the WebSockets manager delivers its events), else
 *  queued to it; either way only while the owner lives - after the owner is gone the socket's callbacks are no-ops. */
void S08WsOnGameThread(const FS08WsAlive& Alive, TFunction<void()> Body) {
  if (IsInGameThread()) {
    const TSharedPtr<bool, ESPMode::ThreadSafe> Pin = Alive.Pin();
    if (Pin.IsValid() && *Pin) Body();
    return;
  }
  AsyncTask(ENamedThreads::GameThread, [Alive, Body = MoveTemp(Body)]() {
    const TSharedPtr<bool, ESPMode::ThreadSafe> Pin = Alive.Pin();
    if (Pin.IsValid() && *Pin) Body();
  });
}
void S08BypassLoopbackProxyEnv(const FString& Url) {
  static bool bReinitDone = false;
  static const TCHAR* ProxyVars[] = {TEXT("HTTP_PROXY"), TEXT("HTTPS_PROXY"), TEXT("http_proxy"), TEXT("https_proxy")};
  bool bClearedAny = false;
  for (const TCHAR* Var : ProxyVars) {
    const FString Current = FPlatformMisc::GetEnvironmentVariable(Var);
    if (!Current.IsEmpty()) {
      bClearedAny = true;
      FPlatformMisc::SetEnvironmentVar(Var, TEXT(""));
    }
#if PLATFORM_WINDOWS
    _wputenv_s(Var, L"");
#endif
  }
#if PLATFORM_WINDOWS
  // Clear narrow UCRT env table as well because libwebsockets reads C getenv("http_proxy") directly.
  _putenv_s("HTTP_PROXY", "");
  _putenv_s("HTTPS_PROXY", "");
  _putenv_s("http_proxy", "");
  _putenv_s("https_proxy", "");
#endif
  if (bClearedAny) {
    if (GConfig) {
      GConfig->SetString(TEXT("HTTP"), TEXT("HttpProxyAddress"), TEXT(""), GEngineIni);
    }
    // Engine startup (e.g. XMPP) loads WebSockets before our first Connect(), caching HTTP_PROXY inside
    // libwebsockets' singleton lws_context. Recycle the module once now that proxy env vars are cleared.
    if (!bReinitDone && FModuleManager::Get().IsModuleLoaded(TEXT("WebSockets"))) {
      bReinitDone = true;
      IModuleInterface& WsMod = FWebSocketsModule::Get();
      WsMod.ShutdownModule();
      WsMod.StartupModule();
      FS08Trace::Write(FString::Printf(TEXT("WS-PROXY recycled WebSockets module without proxy url=%s"), *Url));
    } else {
      FS08Trace::Write(FString::Printf(TEXT("WS-PROXY bypassed loopback proxy env url=%s"), *Url));
    }
  }
}
}  // namespace

bool FS08GraphqlWs::IsLoopbackUrl(const FString& InUrl) {
  FString Work = InUrl.TrimStartAndEnd();
  const int32 SchemeEnd = Work.Find(TEXT("://"));
  if (SchemeEnd != INDEX_NONE) Work = Work.Mid(SchemeEnd + 3);
  const int32 PathIdx = Work.Find(TEXT("/"));
  if (PathIdx != INDEX_NONE) Work = Work.Left(PathIdx);
  const int32 QueryIdx = Work.Find(TEXT("?"));
  if (QueryIdx != INDEX_NONE) Work = Work.Left(QueryIdx);
  const int32 AtIdx = Work.Find(TEXT("@"), ESearchCase::CaseSensitive, ESearchDir::FromEnd);
  if (AtIdx != INDEX_NONE) Work = Work.Mid(AtIdx + 1);
  if (Work.StartsWith(TEXT("["))) {
    const int32 Close = Work.Find(TEXT("]"));
    const FString Host6 = Close != INDEX_NONE ? Work.Mid(1, Close - 1) : FString();
    return Host6 == TEXT("::1") || Host6 == TEXT("0:0:0:0:0:0:0:1");
  }
  const int32 ColonIdx = Work.Find(TEXT(":"));
  const FString Host = (ColonIdx != INDEX_NONE ? Work.Left(ColonIdx) : Work).ToLower();
  return Host == TEXT("localhost") || Host == TEXT("127.0.0.1") || Host.StartsWith(TEXT("127."));
}

FS08GraphqlWs::FS08GraphqlWs(FString InUrl, FString InAccessToken)
    : Url(MoveTemp(InUrl)), AccessToken(MoveTemp(InAccessToken)) {}

FS08GraphqlWs::~FS08GraphqlWs() {
  // Mark dead FIRST so any synchronous close callback fired inside Socket->Close()
  // sees *AliveToken == false and never re-enters this half-destroyed object.
  *AliveToken = false;
  // 2026-10-21 recheck: Ws.Reset() of a live socket (leave, token rotation, session expiry) used to leave the
  // connection open in the WebSockets manager; the next backend restart closed it and its close lambda broadcast
  // through this destroyed object. AliveToken dies with this object (the callbacks check it); the open or connecting
  // transport is closed here so no zombie connection stays behind.
  if (Socket.IsValid() && !bSocketEnded) {
    bSocketEnded = true;
    Socket->Close();
  }
}

TFunction<void(int32, const FString&)> FS08GraphqlWs::MakeTransportEndedHandler(uint64 Serial) {
  return [this, Alive = FS08WsAlive(AliveToken), Serial](int32 StatusCode, const FString& Reason) {
    S08WsOnGameThread(Alive, [this, Serial, StatusCode, Reason]() {
      if (Serial != ActiveSocketSerial || bSocketEnded) return;
      HandleTransportEnded(StatusCode, Reason);
    });
  };
}

void FS08GraphqlWs::Connect() {
  // A dead socket object (closed transport) is replaced here, on the game
  // thread - never from inside the old socket's own close delegate.
  if (Socket.IsValid() && Socket->IsConnected()) return;
  // AUD-P0-21: close any prior connecting/unclosed socket and advance ActiveSocketSerial
  // before binding the new one so delayed callbacks from the old socket cannot bleed in.
  if (Socket.IsValid() && !bSocketEnded) {
    bSocketEnded = true;
    Socket->Close();
  }
  const uint64 Serial = ++ActiveSocketSerial;
  if (IsLoopbackUrl(Url)) {
    // UE5 libwebsockets ignores NO_PROXY and routes loopback WS through HTTP_PROXY (HTTP 400 freeze on "Синхронизация...").
    S08BypassLoopbackProxyEnv(Url);
  }
  Socket = FWebSocketsModule::Get().CreateWebSocket(Url, TEXT("graphql-transport-ws"));
  if (!Socket.IsValid()) return;
  bSocketEnded = false;

  // Every binding holds AliveToken weakly and checks Serial == ActiveSocketSerial.
  const FS08WsAlive Alive(AliveToken);
  Socket->OnConnected().AddLambda([this, Alive, Serial]() {
    S08WsOnGameThread(Alive, [this, Serial]() {
      if (Serial != ActiveSocketSerial || bSocketEnded) return;
      SendConnectionInit();
    });
  });
  Socket->OnMessage().AddLambda([this, Alive, Serial](const FString& Message) {
    S08WsOnGameThread(Alive, [this, Serial, Message]() {
      if (Serial != ActiveSocketSerial || bSocketEnded) return;
      HandleMessage(Message);
    });
  });
  Socket->OnConnectionError().AddLambda(
      [Ended = MakeTransportEndedHandler(Serial)](const FString& Error) { Ended(-1, Error); });
  Socket->OnClosed().AddLambda(
      [Ended = MakeTransportEndedHandler(Serial)](int32 StatusCode, const FString& Reason, bool) {
        Ended(StatusCode, Reason);
      });
  Socket->Connect();
}

void FS08GraphqlWs::SendConnectionInit() {
  // Auth happens at connection level: the backend reads
  // connectionParams.authorization before the GqlAuthGuard runs.
  TSharedRef<FJsonObject> Init = MakeShared<FJsonObject>();
  Init->SetStringField(TEXT("type"), TEXT("connection_init"));
  TSharedRef<FJsonObject> Params = MakeShared<FJsonObject>();
  Params->SetStringField(TEXT("authorization"), TEXT("Bearer ") + AccessToken);
  Init->SetObjectField(TEXT("payload"), Params);
  SendMessage(Init);
}

void FS08GraphqlWs::HandleTransportEnded(int32 StatusCode, const FString& Reason) {
  bAcked = false;
  bSocketEnded = true;
  Pending.Reset();
  // The listeners run on a copy: the owner may destroy this object from its handler (a 4403 close with no refresh
  // path -> EnterSessionExpired -> Ws.Reset()), and the delegate being broadcast must not die mid-broadcast.
  // Nothing below touches this object.
  const FOnWsClosed Listeners = OnClosedTransport;
  Listeners.Broadcast(StatusCode, Reason);
}

void FS08GraphqlWs::Close() {
  // The ack state dies with the close even without a live transport (a
  // force-acked test harness has no Socket): IsStreamReady() must observe
  // the drop immediately, not only after a close handshake.
  bAcked = false;
  Pending.Reset();
  if (!Socket.IsValid()) return;
  // Unconditional: Close() on a socket whose connect is still in flight
  // cancels it. Gating on IsConnected() lets a dropped socket complete its
  // handshake afterwards and ack as a zombie - its OnAcked would subscribe
  // through an object that is about to be destroyed.
  bSocketEnded = true;
  Socket->Close();
}

void FS08GraphqlWs::SendMessage(const TSharedRef<FJsonObject>& Message) {
  FString Serialized;
  TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Serialized);
  FJsonSerializer::Serialize(Message, Writer);
#if WITH_AUTOMATION_TESTS
  SentFramesForTest.Add(Serialized);
#endif
  if (!Socket.IsValid() || !Socket->IsConnected()) return;
  Socket->Send(Serialized);
}

void FS08GraphqlWs::SendComplete(const FString& OperationId) {
  TSharedRef<FJsonObject> Complete = MakeShared<FJsonObject>();
  Complete->SetStringField(TEXT("id"), OperationId);
  Complete->SetStringField(TEXT("type"), TEXT("complete"));
  SendMessage(Complete);
}

FString FS08GraphqlWs::SubscribeGameStateUpdated(const FString& GameId, int32 Since,
                                                 FSnapshotHandler OnSnapshot,
                                                 FErrorHandler OnError) {
  if (!bAcked) {
    OnError({TEXT("PROTOCOL"), TEXT("Subscribe before connection_ack - wait for the handshake"), FString()});
    return FString();
  }
  const FString OperationId = FString::Printf(TEXT("s08-%d"), ++NextOperationId);
  Pending.Add(OperationId, {MoveTemp(OnSnapshot), MoveTemp(OnError)});

  TSharedRef<FJsonObject> Subscribe = MakeShared<FJsonObject>();
  Subscribe->SetStringField(TEXT("id"), OperationId);
  Subscribe->SetStringField(TEXT("type"), TEXT("subscribe"));
  TSharedRef<FJsonObject> Payload = MakeShared<FJsonObject>();
  Payload->SetStringField(TEXT("query"), GQLWsQuery);
  TSharedRef<FJsonObject> Variables = MakeShared<FJsonObject>();
  Variables->SetStringField(TEXT("gameId"), GameId);
  Variables->SetNumberField(TEXT("since"), Since);
  Payload->SetObjectField(TEXT("variables"), Variables);
  Subscribe->SetObjectField(TEXT("payload"), Payload);
  SendMessage(Subscribe);
  return OperationId;
}

void FS08GraphqlWs::Unsubscribe(const FString& OperationId) {
  if (!Pending.Contains(OperationId)) return;
  Pending.Remove(OperationId);
  SendComplete(OperationId);
}

void FS08GraphqlWs::HandleMessage(const FString& Raw) {
  // Truncated/malformed frames are dropped here, BEFORE UE's reader: its
  // ParseStringToken crashes fatally on truncated-string shapes (the
  // crash-safe pre-scan in TryParseJsonObject rejects them instead).
  TSharedPtr<FJsonObject> Message;
  FString Problem;
  if (!FS08Contracts::TryParseJsonObject(Raw, Message, Problem)) {
    UE_LOG(LogTemp, Warning, TEXT("S08 WS: dropped malformed message (%s)"), *Problem);
    // Not silently swallowed: the frame has no readable id, so the owner is
    // notified and decides (bounded recovery or a visible error). This class
    // keeps its pending operations registered - see OnMalformedFrame.
    const FOnMalformedFrame Listeners = OnMalformedFrame;
    Listeners.Broadcast(Problem);
    return;
  }
  FString Type;
  FString Id;
  Message->TryGetStringField(TEXT("type"), Type);
  Message->TryGetStringField(TEXT("id"), Id);

  if (Type == TEXT("connection_ack")) {
    bAcked = true;
    const FOnAcked Listeners = OnAcked;
    Listeners.Broadcast();
    return;
  }
  if (Type == TEXT("ping")) {
    TSharedRef<FJsonObject> Pong = MakeShared<FJsonObject>();
    Pong->SetStringField(TEXT("type"), TEXT("pong"));
    SendMessage(Pong);
    return;
  }
  if (Type == TEXT("pong")) return;

  FPending* Handler = Pending.Find(Id);
  if (!Handler) return; // complete/next after unsubscribe

  if (Type == TEXT("next")) {
    const TSharedPtr<FJsonObject>* Payload = nullptr;
    Message->TryGetObjectField(TEXT("payload"), Payload);
    if (Payload && Payload->IsValid()) {
      const TArray<TSharedPtr<FJsonValue>>* NextErrors = nullptr;
      if ((*Payload)->TryGetArrayField(TEXT("errors"), NextErrors) && NextErrors &&
          NextErrors->Num() > 0) {
        const FString Reason = JoinErrorMessages(*NextErrors);
        SendComplete(Id);
        Pending.Remove(Id);
        const FOnOperationEnded Listeners = OnOperationEnded;
        Listeners.Broadcast(Id, Reason.IsEmpty() ? TEXT("gameStateUpdated 'next' failed") : Reason);
        return;
      }
    }
    const TSharedPtr<FJsonObject>* Data = nullptr;
    if (Payload && Payload->IsValid() && (*Payload)->TryGetObjectField(TEXT("data"), Data) &&
        Data && Data->IsValid()) {
      const TSharedPtr<FJsonObject>* Event = nullptr;
      if ((*Data)->TryGetObjectField(TEXT("gameStateUpdated"), Event) && Event && Event->IsValid()) {
        FS08Snapshot Snapshot;
        FS08GraphQLError Error;
        if (FS08Contracts::ParseGameStateUpdated(Event->ToSharedRef(), Snapshot, Error)) {
          // Copy handler before invoking so re-entrant Unsubscribe/Close cannot invalidate it.
          const FSnapshotHandler OnSnapshot = Handler->OnSnapshot;
          if (OnSnapshot) OnSnapshot(Snapshot);
        } else {
          SendComplete(Id);
          Pending.Remove(Id);
          const FOnOperationEnded Listeners = OnOperationEnded;
          Listeners.Broadcast(Id, Error.Message.IsEmpty()
                                      ? TEXT("gameStateUpdated event failed to parse")
                                      : Error.Message);
        }
        return;
      }
    }
    SendComplete(Id);
    Pending.Remove(Id);
    const FOnOperationEnded Listeners = OnOperationEnded;
    Listeners.Broadcast(Id, TEXT("gameStateUpdated 'next' payload has unexpected shape"));
    return;
  }
  if (Type == TEXT("error")) {
    // graphql-transport-ws sends 'error' with an ARRAY of GraphQL error
    // objects; older servers send a single object. Accept both.
    FString Reason = TEXT("subscription failed");
    const TArray<TSharedPtr<FJsonValue>>* ErrorArray = nullptr;
    if (Message->TryGetArrayField(TEXT("payload"), ErrorArray) && ErrorArray) {
      const FString Joined = JoinErrorMessages(*ErrorArray);
      if (!Joined.IsEmpty()) Reason = Joined;
    } else {
      const TSharedPtr<FJsonObject>* Payload = nullptr;
      if (Message->TryGetObjectField(TEXT("payload"), Payload) && Payload->IsValid()) {
        FString Single;
        if ((*Payload)->TryGetStringField(TEXT("message"), Single) && !Single.IsEmpty()) {
          Reason = Single;
        }
      }
    }
    // AUD-P0-21: remove Pending and extract handler BEFORE invoking OnError, and pin AliveToken
    // so a re-entrant Close/Destroy inside OnError cannot UAF `this` before OnOperationEnded.
    FErrorHandler ErrorCb = MoveTemp(Handler->OnError);
    Pending.Remove(Id);
    const FS08WsAlive Alive(AliveToken);
    if (ErrorCb) ErrorCb({TEXT("PROTOCOL"), Reason, FString()});
    const TSharedPtr<bool, ESPMode::ThreadSafe> Pin = Alive.Pin();
    if (!Pin.IsValid() || !(*Pin)) return;
    const FOnOperationEnded Listeners = OnOperationEnded;
    Listeners.Broadcast(Id, Reason);
    return;
  }
  if (Type == TEXT("complete")) {
    Pending.Remove(Id);
    const FOnOperationEnded Listeners = OnOperationEnded;
    Listeners.Broadcast(Id, TEXT("complete"));
  }
}

FString FS08GraphqlWs::JoinErrorMessages(const TArray<TSharedPtr<FJsonValue>>& Errors) {
  TArray<FString> Messages;
  for (const TSharedPtr<FJsonValue>& Value : Errors) {
    const TSharedPtr<FJsonObject>* Object = nullptr;
    if (!Value.IsValid() || !Value->TryGetObject(Object) || !Object || !Object->IsValid()) continue;
    FString Message;
    if ((*Object)->TryGetStringField(TEXT("message"), Message) && !Message.IsEmpty()) {
      Messages.Add(Message);
    }
  }
  return FString::Join(Messages, TEXT("; "));
}
