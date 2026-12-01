// ROAD-01 Stage 1: UGameInstanceSubsystem owning the authoritative FS08FlowController
// session lifecycle (HTTP/WS transport, auth/room/match stream, clean Deinitialize teardown).
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "S08FlowController.h"
#include "S08MatchSessionSubsystem.generated.h"

UCLASS()
class UNMATCHED_API US08MatchSessionSubsystem : public UGameInstanceSubsystem {
  GENERATED_BODY()

public:
  virtual void Initialize(FSubsystemCollectionBase& Collection) override;
  virtual void Deinitialize() override;

  /** Resolves the configured GraphQL HTTP endpoint (GGameIni + -S08Api= override) and derives the WS URL. */
  static void ResolveEndpoints(FString& OutHttpUrl, FString& OutWsUrl);

  /** Returns the active FS08FlowController session, creating (or recreating) it if missing, endpoints changed, or forced. */
  TSharedPtr<FS08FlowController> CreateOrGetSession(const FString& HttpUrl, const FString& WsUrl,
                                                    bool bForceRecreate = false);

  /** Convenience overload resolving endpoints via ResolveEndpoints(). */
  TSharedPtr<FS08FlowController> CreateOrGetDefaultSession(bool bForceRecreate = false);

  /** Current session handle (null if not created or already reset). */
  TSharedPtr<FS08FlowController> GetSession() const { return Session; }

  /** True when a live FS08FlowController session is owned by this subsystem. */
  bool HasActiveSession() const { return Session.IsValid(); }

  /** Tears down the current FS08FlowController (cancelling in-flight HTTP & closing WS via ~FS08FlowController). */
  void ResetSession();

  const FString& GetHttpUrl() const { return ConfiguredHttpUrl; }
  const FString& GetWsUrl() const { return ConfiguredWsUrl; }
  int32 GetSessionGeneration() const { return SessionGeneration; }

private:
  TSharedPtr<FS08FlowController> Session;
  FString ConfiguredHttpUrl;
  FString ConfiguredWsUrl;
  int32 SessionGeneration = 0;
};
