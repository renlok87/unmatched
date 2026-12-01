// ROAD-01 Stage 1: US08MatchSessionSubsystem implementation.
#include "S08MatchSessionSubsystem.h"

#include "S08Contracts.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"

void US08MatchSessionSubsystem::Initialize(FSubsystemCollectionBase& Collection) {
  Super::Initialize(Collection);
}

void US08MatchSessionSubsystem::Deinitialize() {
  ResetSession();
  Super::Deinitialize();
}

void US08MatchSessionSubsystem::ResolveEndpoints(FString& OutHttpUrl, FString& OutWsUrl) {
  OutHttpUrl.Reset();
  if (GConfig) {
    GConfig->GetString(TEXT("Unmatched.API"), TEXT("GraphQLUrl"), OutHttpUrl, GGameIni);
  }
  // -S08Api override lets packaged/evidence runs target the worktree-local
  // backend without touching the committed ini default.
  FParse::Value(FCommandLine::Get(), TEXT("S08Api="), OutHttpUrl);
  // AUD-P0-22: scheme-aware http(s) -> ws(s) conversion so TLS backends use wss://.
  OutWsUrl = FS08Contracts::HttpUrlToWsUrl(OutHttpUrl);
}

TSharedPtr<FS08FlowController> US08MatchSessionSubsystem::CreateOrGetSession(const FString& HttpUrl,
                                                                             const FString& WsUrl,
                                                                             bool bForceRecreate) {
  if (Session.IsValid() && !bForceRecreate && ConfiguredHttpUrl == HttpUrl && ConfiguredWsUrl == WsUrl) {
    return Session;
  }
  ResetSession();
  ConfiguredHttpUrl = HttpUrl;
  ConfiguredWsUrl = WsUrl;
  Session = MakeShared<FS08FlowController>(HttpUrl, WsUrl);
  ++SessionGeneration;
  return Session;
}

TSharedPtr<FS08FlowController> US08MatchSessionSubsystem::CreateOrGetDefaultSession(bool bForceRecreate) {
  FString HttpUrl;
  FString WsUrl;
  ResolveEndpoints(HttpUrl, WsUrl);
  return CreateOrGetSession(HttpUrl, WsUrl, bForceRecreate);
}

void US08MatchSessionSubsystem::ResetSession() {
  if (Session.IsValid()) {
    Session.Reset();
  }
  ConfiguredHttpUrl.Reset();
  ConfiguredWsUrl.Reset();
}
