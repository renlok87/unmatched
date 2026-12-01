// VS-7 SC-03...SC-05 (docs/game-design/visual/06-tasks/screens.csv; 04-hud-spec.md §1.1): the BOOT pass of the flow
// controller after the login - the board catalogue (boardList: Board row id -> name), the own live match after a
// restart (myGames IN_PROGRESS) and its return. None of these change the stage by itself; the BOOT screen
// (UI/UmScreenBoot.h) reads the states. heroList stays FS08FlowController::FetchHeroes (it counts its failures).
// GD-038: the refresh token stays in memory only, so a fresh client has no session to check: BOOT runs its
// session stage, goes to LOGIN and continues with the catalogue after the login (ВР-VS7-01).
#include "S08FlowController.h"
#include "S08Protocol.h"
#include "UI/UmCardMedia.h"

namespace {
// Contract 2.1 (AUD-P1-18): read-only catalogBoards (Prisma CUIDs + topological boards).
const TCHAR* BootBoardsQuery =
    TEXT("query BL($limit: Int) { catalogBoards(limit: $limit) { items { id name nameEn nameRu hasTopology } } }");
const TCHAR* BootServerInfoQuery = TEXT("query SI { serverInfo { protocol } }");
const TCHAR* BootActiveGameQuery =
    TEXT("query MA($status: GameStatus) { myGames(filters: { status: $status }) {")
    TEXT(" id code status mode hostId boardId")
    TEXT(" players { userId username heroId isReady seatOrder } } }");
}  // namespace

void FS08FlowController::FetchBoards() {
  BoardsState = EBootQuery::Loading;
  TSharedRef<FJsonObject> Variables = MakeShared<FJsonObject>();
  Variables->SetNumberField(TEXT("limit"), 100);
  const int32 Gen = AuthGeneration;
  SendHttp(BootBoardsQuery, Variables,
           [this, Gen](bool bOk, const TArray<FS08GraphQLError>& Errors, TSharedPtr<FJsonObject> Data, const FString&) {
             if (AuthGeneration != Gen) return;  // another session's answer
             const TSharedPtr<FJsonObject>* List = nullptr;
             const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
             if (!bOk || !Data.IsValid() || !Data->TryGetObjectField(TEXT("catalogBoards"), List) || !List ||
                 !(*List)->TryGetArrayField(TEXT("items"), Items) || !Items) {
               BoardsState = EBootQuery::Failed;
               Trace(TEXT("BOARDS failed: ") + (Errors.Num() ? Errors[0].Message : FString(TEXT("no list"))));
               return;
             }
             BoardRows.Reset();
             for (const TSharedPtr<FJsonValue>& Value : *Items) {
               const TSharedPtr<FJsonObject>* Row = nullptr;
               if (!Value.IsValid() || !Value->TryGetObject(Row) || !Row->IsValid()) continue;
               FString Id;
               if (!(*Row)->TryGetStringField(TEXT("id"), Id) || Id.IsEmpty()) continue;
               FBoardRowNames& N = BoardRows.Add(Id);
               (*Row)->TryGetStringField(TEXT("name"), N.Name);
               (*Row)->TryGetStringField(TEXT("nameEn"), N.NameEn);
               (*Row)->TryGetStringField(TEXT("nameRu"), N.NameRu);
             }
             BoardNamesLang.Reset();  // GetBoardNames rebuilds
             BoardsState = EBootQuery::Done;
             Trace(FString::Printf(TEXT("BOARDS loaded %d"), BoardRows.Num()));
           });
}

const TMap<FString, FString>& FS08FlowController::GetBoardNames() const {
  const FString Lang = UmCardMedia::PreferredLang();
  if (Lang != BoardNamesLang) {
    BoardNamesLang = Lang;
    BoardNames.Reset();
    const bool bRu = Lang != TEXT("en");
    for (const TPair<FString, FBoardRowNames>& P : BoardRows) {
      const FBoardRowNames& N = P.Value;
      FString Shown = bRu ? N.NameRu.TrimStartAndEnd() : FString();
      if (Shown.IsEmpty()) Shown = N.NameEn.TrimStartAndEnd();
      if (Shown.IsEmpty()) Shown = N.Name;
      BoardNames.Add(P.Key, Shown);
    }
  }
  return BoardNames;
}

FString FS08FlowController::GetBoardKeyName(const FString& BoardId) const {
  const FBoardRowNames* Row = BoardRows.Find(BoardId);
  if (!Row) return FString();
  const FString En = Row->NameEn.TrimStartAndEnd();
  return !En.IsEmpty() ? En : Row->Name.TrimStartAndEnd();
}

void FS08FlowController::FetchServerInfo() {
  ServerInfoState = EBootQuery::Loading;
  ServerProtocol = -1;
  const int32 Gen = AuthGeneration;
  SendHttp(BootServerInfoQuery, MakeShared<FJsonObject>(),
           [this, Gen](bool bOk, const TArray<FS08GraphQLError>& Errors, TSharedPtr<FJsonObject> Data, const FString& Body) {
             if (AuthGeneration != Gen) return;
             const TSharedPtr<FJsonObject>* Info = nullptr;
             double Protocol = 0.0;
             if (bOk && Data.IsValid() && Data->TryGetObjectField(TEXT("serverInfo"), Info) && Info &&
                 (*Info)->TryGetNumberField(TEXT("protocol"), Protocol)) {
               ServerProtocol = static_cast<int32>(Protocol);
             } else if (Body.Contains(TEXT("Cannot query field")) && Body.Contains(TEXT("serverInfo"))) {
               // HTTP 400 GRAPHQL_VALIDATION_FAILED (the body's JSON escapes the quotes): a server older than the check
               ServerProtocol = 0;
             } else {
               ServerInfoState = EBootQuery::Failed;
               Trace(TEXT("SERVER info failed: ") + (Errors.Num() ? Errors[0].Message : FString(TEXT("no answer"))));
               return;
             }
             ServerInfoState = EBootQuery::Done;
             Trace(FString::Printf(TEXT("SERVER protocol=%d client=%d%s"), ServerProtocol, S08ClientProtocol,
                                   ServerProtocol == S08ClientProtocol ? TEXT("") : TEXT(" MISMATCH")));
           });
}

void FS08FlowController::FetchActiveGame() {
  ActiveGameState = EBootQuery::Loading;
  ActiveGame = FS08RoomState();
  ActiveGameRow.Reset();
  TSharedRef<FJsonObject> Variables = MakeShared<FJsonObject>();
  Variables->SetStringField(TEXT("status"), TEXT("IN_PROGRESS"));
  const int32 Gen = AuthGeneration;
  SendHttp(BootActiveGameQuery, Variables,
           [this, Gen](bool bOk, const TArray<FS08GraphQLError>& Errors, TSharedPtr<FJsonObject> Data, const FString&) {
             if (AuthGeneration != Gen) return;
             const TArray<TSharedPtr<FJsonValue>>* Games = nullptr;
             if (!bOk || !Data.IsValid() || !Data->TryGetArrayField(TEXT("myGames"), Games) || !Games) {
               ActiveGameState = EBootQuery::Failed;
               Trace(TEXT("RESUME check failed: ") + (Errors.Num() ? Errors[0].Message : FString(TEXT("no list"))));
               return;
             }
             for (const TSharedPtr<FJsonValue>& Value : *Games) {
               const TSharedPtr<FJsonObject>* Game = nullptr;
               if (!Value.IsValid() || !Value->TryGetObject(Game) || !Game->IsValid()) continue;
               FString Status;
               if (!(*Game)->TryGetStringField(TEXT("status"), Status) || Status != TEXT("IN_PROGRESS")) continue;
               ActiveGameRow = *Game;
               (*Game)->TryGetStringField(TEXT("id"), ActiveGame.GameId);
               ActiveGame.Status = Status;
               (*Game)->TryGetStringField(TEXT("mode"), ActiveGame.Mode);
               (*Game)->TryGetStringField(TEXT("hostId"), ActiveGame.HostId);
               (*Game)->TryGetStringField(TEXT("boardId"), ActiveGame.BoardId);
               const TArray<TSharedPtr<FJsonValue>>* Players = nullptr;
               if ((*Game)->TryGetArrayField(TEXT("players"), Players) && Players) {
                 for (const TSharedPtr<FJsonValue>& P : *Players) {
                   const TSharedPtr<FJsonObject>* Player = nullptr;
                   if (!P.IsValid() || !P->TryGetObject(Player) || !Player->IsValid()) continue;
                   FS08RoomPlayer Entry;
                   (*Player)->TryGetStringField(TEXT("userId"), Entry.UserId);
                   (*Player)->TryGetStringField(TEXT("username"), Entry.Username);
                   (*Player)->TryGetStringField(TEXT("heroId"), Entry.HeroId);
                   ActiveGame.Players.Add(MoveTemp(Entry));
                 }
               }
               break;
             }
             ActiveGameState = EBootQuery::Done;
             // the id is no secret (the RECOVER line prints it too); no room code in the trace
             Trace(FString::Printf(TEXT("RESUME check game=%s mode=%s"),
                                   ActiveGame.GameId.IsEmpty() ? TEXT("-") : *ActiveGame.GameId,
                                   ActiveGame.Mode.IsEmpty() ? TEXT("-") : *ActiveGame.Mode));
           });
}

bool FS08FlowController::ResumeActiveGame() {
  if (!ActiveGameRow.IsValid() || ActiveGame.GameId.IsEmpty()) return false;
  if (!CanEnterRoomFlow(TEXT("RESUME"))) return false;
  ParseRoomFrom(ActiveGameRow);
  Room.bResuming = Room.Status == TEXT("IN_PROGRESS");
  Trace(TEXT("RESUME room=") + Room.GameId + TEXT(" status=") + Room.Status);
  SetStage(ES08Stage::Room);
  OnRoom.Broadcast(Room);
  // the guest's IN_PROGRESS path of HandleRoomResponse: the barrier read + the stream, stage Started
  if (Stage == ES08Stage::Room && Room.Status == TEXT("IN_PROGRESS")) AttachGameStateStream();
  return true;
}
