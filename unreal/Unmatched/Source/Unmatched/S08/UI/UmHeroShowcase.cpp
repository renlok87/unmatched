// SEL 3D hero showcases - see UmHeroShowcase.h.
#include "UmHeroShowcase.h"
#include "UmHudTheme.h"
#include "UmPortrait.h"

#include "../S08TraceLog.h"
#include "Animation/AnimSequenceBase.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "MediaPlayer.h"
#include "MediaTexture.h"
#include "HAL/IConsoleManager.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

namespace {
int32 GShowcaseOverride = -1;  // -1 = the command line

// The side origins (local to the actor): far enough apart that a side's lights never reach the other figure.
const FVector SideOrigin[2] = {FVector(0.0, -2000.0, 0.0), FVector(0.0, 2000.0, 0.0)};
// The look of the stage (tuned live; the figure is ~55 uu tall on its pedestal).
constexpr float CaptureFovDeg = 24.0f;      // horizontal; a long lens flatters the miniature
constexpr float FrameMargin = 1.22f;        // vertical room around pedestal bottom .. bounds top
constexpr float CameraHeightK = 0.42f;      // camera height as a part of the figure height (slightly low: heroic)
constexpr float KeyCandela = 7.0f;
constexpr float RimCandela = 3.0f;
constexpr float FillCandela = 1.6f;
constexpr float LightReachUU = 600.0f;
constexpr float ExposureBias = 0.0f;     // manual exposure of the captures (EV)
constexpr int32 StageChannel = 2;           // lighting channel 2: no board light reaches the figures
constexpr float HiPolyYawSide0Deg = 45.0f;    // the imported Tripo source (glTF axes after Interchange), left niche
constexpr float HiPolyYawSide1Deg = 135.0f;  // right niche
// King Arthur's regenerated source holds the sword upright before his right shoulder: at the shared three-quarter turn
// the blade crosses his face (blind round 3) - his own yaw per side (tuned live: um.Showcase.ArthurYaw0 / 1, -1 = table)
constexpr float ArthurYawSide0Deg = 85.0f;   // live frames 2026-10-16: 25-65 the blade crosses the face, 85 clear
constexpr float ArthurYawSide1Deg = 95.0f;   // the mirror of side 0 (45/135 -> 85/95)
TAutoConsoleVariable<float> CVarArthurYaw0(TEXT("um.Showcase.ArthurYaw0"), -1.0f, TEXT("SEL: Arthur high-poly yaw, left niche (-1 = code)"));
TAutoConsoleVariable<float> CVarArthurYaw1(TEXT("um.Showcase.ArthurYaw1"), -1.0f, TEXT("SEL: Arthur high-poly yaw, right niche (-1 = code)"));
}  // namespace

namespace UmShowcase {
bool Enabled() {
  if (GShowcaseOverride >= 0) return GShowcaseOverride == 1;
  return !FParse::Param(FCommandLine::Get(), LegacyFlagName);
}
void SetEnabledOverrideForTest(bool bEnabled) { GShowcaseOverride = bEnabled ? 1 : 0; }
void ResetEnabledOverrideForTest() { GShowcaseOverride = -1; }
FString FighterForSlug(FName Slug, const FString& Fallback) {
  const FString Want = Slug.ToString().ToLower();
  if (!Want.IsEmpty()) {
    for (const S08HeroesV2::FHeroSpec& Spec : S08HeroesV2::Specs()) {
      if (UmPortrait::SlugOf(Spec.FighterName) == Want ||
          (!Spec.GameplayAlias.IsEmpty() && UmPortrait::SlugOf(Spec.GameplayAlias) == Want)) return Spec.FighterName;
    }
  }
  return Fallback;
}
float PushFov(float BaseFov, double Seconds) {
  // in 0.25 s to 20/24 of the FOV, back in 0.40 s (02-DESIGN.md §3 «Фиксация»)
  constexpr double In = 0.25, Out = 0.40;
  const float Near = BaseFov * (20.0f / 24.0f);
  if (Seconds < 0.0 || Seconds >= In + Out) return BaseFov;
  if (Seconds < In) return FMath::InterpEaseOut(BaseFov, Near, static_cast<float>(Seconds / In), 2.0f);
  return FMath::InterpEaseInOut(Near, BaseFov, static_cast<float>((Seconds - In) / Out), 2.0f);
}
bool HiPolyRequested() { return !FParse::Param(FCommandLine::Get(), V2FlagName); }
FString HiPolyPath(const TCHAR* Key) {
  if (!Key) return FString();
  for (const S08HeroesV2::FHeroSpec& Spec : S08HeroesV2::Specs()) {
    if (Spec.Key == Key) return Spec.ShowcaseMeshPath;
  }
  return FString();
}
FString VideoPath(const TCHAR* Key) {
  if (!Key) return FString();
  for (const S08HeroesV2::FHeroSpec& Spec : S08HeroesV2::Specs()) {
    if (Spec.Key == Key) return Spec.ShowcaseVideoPath;
  }
  return FString();
}
FString ResolveVideoFile(const FString& RelativePath) {
  if (RelativePath.IsEmpty()) return FString();
  const FString Full = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectContentDir(), RelativePath));
  return FPaths::FileExists(Full) ? Full : FString();
}
FString HiPolyMaterialPath(const TCHAR* Key, const FString& Part, ES08TeamSlot Look) {
  return FString::Printf(TEXT("/Game/PipelineCandidates/%s/HPLD/Materials/MI_%s_HP_%s_%s.MI_%s_HP_%s_%s"), Key, Key, *Part,
                         S08TeamSlotName(Look), Key, *Part, S08TeamSlotName(Look));
}
float FigureYawDeg(int32 Side) {
  // The camera looks along +X (its right is +Y). Rig v2 faces +X at yaw 0: 180 faces the camera; side 0 turns towards
  // the image right (+Y, yaw 90) -> 135, side 1 towards the image left (-Y, yaw 270) -> 225 (checked on the live
  // frames of 2026-10-16: 135 looks right, 225 looks left).
  return Side == 0 ? 135.0f : 225.0f;
}
}  // namespace UmShowcase

AUmHeroShowcase::AUmHeroShowcase() {
  PrimaryActorTick.bCanEverTick = true;
  // AUD-P1-29: start asleep; tick/anim/mips enable only while SetActive(true)
  PrimaryActorTick.bStartWithTickEnabled = false;
  Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
  SetRootComponent(Root);
  for (int32 S = 0; S < 2; ++S) {
    const FString Sfx = FString::Printf(TEXT("%d"), S);
    Base[S] = CreateDefaultSubobject<UStaticMeshComponent>(*(TEXT("Base") + Sfx));
    Base[S]->SetupAttachment(Root);
    Backdrop[S] = CreateDefaultSubobject<UStaticMeshComponent>(*(TEXT("Backdrop") + Sfx));
    Backdrop[S]->SetupAttachment(Root);
    Backdrop[S]->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Backdrop[S]->SetCastShadow(false);
    Backdrop[S]->LightingChannels.bChannel0 = false;
    Backdrop[S]->LightingChannels.bChannel2 = true;
    HiPoly[S] = CreateDefaultSubobject<UStaticMeshComponent>(*(TEXT("HiPoly") + Sfx));
    HiPoly[S]->SetupAttachment(Root);
    HiPoly[S]->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HiPoly[S]->LightingChannels.bChannel0 = false;
    HiPoly[S]->LightingChannels.bChannel2 = true;
    HiPoly[S]->bForceMipStreaming = false;
    HiPoly[S]->SetVisibility(false);
    Body[S] = CreateDefaultSubobject<USkeletalMeshComponent>(*(TEXT("Body") + Sfx));
    Body[S]->SetupAttachment(Root);
    // never rendered by the main view: pose ticks only while showcase is active (AUD-P1-29)
    Body[S]->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    // the close-up shows every texel: the top LOD; mips pinned only while active
    Body[S]->SetForcedLOD(1);
    Body[S]->bForceMipStreaming = false;
    Base[S]->bForceMipStreaming = false;
    for (UPrimitiveComponent* P : {static_cast<UPrimitiveComponent*>(Base[S]), static_cast<UPrimitiveComponent*>(Body[S])}) {
      P->SetCollisionEnabled(ECollisionEnabled::NoCollision);
      P->SetCastShadow(true);
      P->LightingChannels.bChannel0 = false;
      P->LightingChannels.bChannel2 = true;
    }
    auto MakeLight = [this, &Sfx](const TCHAR* Name, float Cd, const FLinearColor& Color) {
      UPointLightComponent* L = CreateDefaultSubobject<UPointLightComponent>(*(FString(Name) + Sfx));
      L->SetupAttachment(Root);
      L->SetIntensityUnits(ELightUnits::Candelas);
      L->SetIntensity(Cd);
      L->SetLightColor(Color);
      L->SetAttenuationRadius(LightReachUU);
      L->LightingChannels.bChannel0 = false;
      L->LightingChannels.bChannel2 = true;
      L->SetCastShadows(true);
      return L;
    };
    Key[S] = MakeLight(TEXT("Key"), KeyCandela, FLinearColor(1.0f, 0.92f, 0.80f));
    Key[S]->SetSourceRadius(6.0f);  // soft key shadows on the miniature (~55 uu)
    RimLight[S] = MakeLight(TEXT("Rim"), RimCandela, S08TeamPalette::RingFill(S == 0 ? ES08TeamSlot::P1 : ES08TeamSlot::P2));
    Fill[S] = MakeLight(TEXT("Fill"), FillCandela, FLinearColor(0.70f, 0.78f, 1.0f));
    Fill[S]->SetCastShadows(false);
    Capture[S] = CreateDefaultSubobject<USceneCaptureComponent2D>(*(TEXT("Capture") + Sfx));
    Capture[S]->SetupAttachment(Root);
    USceneCaptureComponent2D* C = Capture[S];
    C->FOVAngle = CaptureFovDeg;
    C->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
    C->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
    C->bCaptureEveryFrame = false;
    C->bCaptureOnMovement = false;
    C->bAlwaysPersistRenderingState = true;
    C->ShowOnlyComponents.Add(Backdrop[S]);
    C->ShowOnlyComponents.Add(Base[S]);
    C->ShowOnlyComponents.Add(HiPoly[S]);
    C->ShowOnlyComponents.Add(Body[S]);
    C->ShowFlags.SetAtmosphere(false);
    C->ShowFlags.SetFog(false);
    C->ShowFlags.SetVolumetricFog(false);
    C->ShowFlags.SetSkyLighting(false);
    C->ShowFlags.SetMotionBlur(false);
    C->ShowFlags.SetDirectionalLights(false);
    C->ShowFlags.SetTemporalAA(true);  // with bAlwaysPersistRenderingState the capture keeps its TAA history
    C->ShowFlags.SetAntiAliasing(true);
    FPostProcessSettings& PP = C->PostProcessSettings;
    PP.bOverride_DynamicGlobalIlluminationMethod = true;
    PP.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
    PP.bOverride_ReflectionMethod = true;
    PP.ReflectionMethod = EReflectionMethod::None;
    PP.bOverride_AutoExposureMethod = true;
    PP.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
    PP.bOverride_AutoExposureBias = true;
    PP.AutoExposureBias = ExposureBias;
    PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
    PP.AutoExposureApplyPhysicalCameraExposure = false;
    PP.bOverride_VignetteIntensity = true;
    PP.VignetteIntensity = 0.0f;
    PP.bOverride_BloomIntensity = true;
    PP.BloomIntensity = 0.2f;
  }
  Clips0.SetNum(S08HeroesV2::ClipCount);
  Clips1.SetNum(S08HeroesV2::ClipCount);
}

AUmHeroShowcase* AUmHeroShowcase::FindExisting(UWorld* World) {
  if (!World) return nullptr;
  for (TActorIterator<AUmHeroShowcase> It(World); It; ++It) return *It;
  return nullptr;
}

AUmHeroShowcase* AUmHeroShowcase::Get(UWorld* World) {
  if (!World || !UmShowcase::Enabled()) return nullptr;
  if (AUmHeroShowcase* Existing = FindExisting(World)) return Existing;
  FActorSpawnParameters P;
  P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
  P.ObjectFlags |= RF_Transient;
  AUmHeroShowcase* A = World->SpawnActor<AUmHeroShowcase>(AUmHeroShowcase::StaticClass(),
                                                         FTransform(FVector(UmShowcase::ShowcaseOffsetUU, 0.0, 0.0)), P);
  if (A) {
    A->EnsureTargets();
    for (int32 S = 0; S < 2; ++S) A->TraceSide(S);
  }
  return A;
}

void AUmHeroShowcase::EnsureTargets() {
  UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
  UMaterialInterface* PlaneMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
  for (int32 S = 0; S < 2; ++S) {
    if (PlaneMesh && !Backdrop[S]->GetStaticMesh()) {
      Backdrop[S]->SetStaticMesh(PlaneMesh);
      if (PlaneMat) {
        UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(PlaneMat, this);
        Mid->SetVectorParameterValue(TEXT("Color"), UUmHudTheme::Get().Color(TEXT("card.navy")));
        Backdrop[S]->SetMaterial(0, Mid);
      }
    }
    if (Target[S]) continue;
    UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(this, *FString::Printf(TEXT("RT_Showcase%d"), S));
    RT->ClearColor = FLinearColor::Black;
    RT->bAutoGenerateMips = true;
    RT->MipsSamplerFilter = TF_Trilinear;
    // FinalColorLDR is already display-encoded: a linear (non-sRGB) target keeps it as is - an sRGB target encoded it
    // twice (the live frame of 2026-10-16: a pale, washed-out Medusa)
    RT->InitCustomFormat(UmShowcase::TargetW, UmShowcase::TargetH, PF_B8G8R8A8, /*bForceLinearGamma*/ true);
    RT->UpdateResourceImmediate(true);
    Target[S] = RT;
    Capture[S]->TextureTarget = RT;
  }
}

void AUmHeroShowcase::SetActive(bool bInActive) {
  if (bActive == bInActive) return;
  bActive = bInActive;
  // AUD-P1-29: sleep actor tick, skeletal pose refresh, forced mip streaming and video decoding while inactive
  SetActorTickEnabled(bActive);
  if (bActive) EnsureTargets();
  for (int32 S = 0; S < 2; ++S) {
    if (Body[S]) {
      Body[S]->VisibilityBasedAnimTickOption =
          bActive ? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
                  : EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
      Body[S]->bForceMipStreaming = bActive;
    }
    if (Base[S]) Base[S]->bForceMipStreaming = bActive;
    if (HiPoly[S]) HiPoly[S]->bForceMipStreaming = bActive;
    if (Capture[S]) Capture[S]->bCaptureEveryFrame = bActive && !(bUsingVideo[S] && bVideoReady[S]);
    if (bUsingVideo[S] && VideoPlayer[S]) {
      if (bActive) {
        VideoPlayer[S]->Play();
      } else {
        VideoPlayer[S]->Pause();
      }
    }
    TraceSide(S);
  }
}

void AUmHeroShowcase::ReleaseSides() {
  for (int32 S = 0; S < 2; ++S) {
    SetHero(S, FString(), SideLook[S]);
  }
  SetActive(false);
}

void AUmHeroShowcase::CancelPendingLoad(int32 Side) {
  if (Side < 0 || Side > 1) return;
  ++LoadSerial[Side];
  if (PendingLoad[Side].IsValid()) {
    PendingLoad[Side]->CancelHandle();
    PendingLoad[Side].Reset();
  }
}

void AUmHeroShowcase::StopVideo(int32 Side) {
  if (Side < 0 || Side > 1) return;
  bUsingVideo[Side] = false;
  bVideoReady[Side] = false;
  ActiveVideoRel[Side].Reset();
  if (VideoPlayer[Side]) VideoPlayer[Side]->Close();
}

void AUmHeroShowcase::HandleMediaOpened(int32 Side, const FString& OpenedUrl) {
  (void)OpenedUrl;
  if (Side < 0 || Side > 1 || !VideoPlayer[Side]) return;
  // AUD-P1-29: prevent async OpenFile race from decoding invisibly when showcase was deactivated or switched
  if (!bUsingVideo[Side]) {
    VideoPlayer[Side]->Close();
    return;
  }
  VideoPlayer[Side]->SetLooping(true);
  VideoPlayer[Side]->SetNativeVolume(0.0f);
  if (bActive) {
    VideoPlayer[Side]->Play();
  } else {
    VideoPlayer[Side]->Pause();
  }
}

void AUmHeroShowcase::HandleMediaOpenFailed(int32 Side, const FString& FailedUrl) {
  if (Side < 0 || Side > 1) return;
  const FString Rel = ActiveVideoRel[Side];
  StopVideo(Side);
  if (Capture[Side]) Capture[Side]->bCaptureEveryFrame = bActive;
  FS08Trace::Write(FString::Printf(TEXT("SHOWCASE side=%d videoFailed=1 path=%s url=%s"), Side, *Rel, *FailedUrl));
  TraceSide(Side);
}

void AUmHeroShowcase::OnMediaOpened0(FString OpenedUrl) { HandleMediaOpened(0, OpenedUrl); }
void AUmHeroShowcase::OnMediaOpened1(FString OpenedUrl) { HandleMediaOpened(1, OpenedUrl); }
void AUmHeroShowcase::OnMediaOpenFailed0(FString FailedUrl) { HandleMediaOpenFailed(0, FailedUrl); }
void AUmHeroShowcase::OnMediaOpenFailed1(FString FailedUrl) { HandleMediaOpenFailed(1, FailedUrl); }

void AUmHeroShowcase::EndPlay(const EEndPlayReason::Type EndPlayReason) {
  CancelPendingLoad(0);
  CancelPendingLoad(1);
  StopVideo(0);
  StopVideo(1);
  Super::EndPlay(EndPlayReason);
}

void AUmHeroShowcase::RequestActive() {
  LastRequestFrame = GFrameCounter;
  if (!bActive) SetActive(true);
}

void AUmHeroShowcase::SetHero(int32 Side, const FString& FighterName, ES08TeamSlot Look) {
  if (Side < 0 || Side > 1) return;
  using namespace S08HeroesV2;
  const FHeroSpec* NewSpec = FighterName.IsEmpty() ? nullptr : Find(true, FlagEnabled(), FighterName);
  if (NewSpec == RequestedSpec[Side] && Look == RequestedLook[Side] &&
      (NewSpec == Spec[Side] || PendingLoad[Side].IsValid())) {
    return;
  }
  RequestedSpec[Side] = NewSpec;
  RequestedLook[Side] = Look;
  CancelPendingLoad(Side);
  if (!NewSpec) {
    ApplyLoadedHero(Side, nullptr, Look, FighterName);
    return;
  }
  // AUD-P1-29: stream showcase meshes/materials/clips asynchronously via FStreamableManager on live renderer
  if (FApp::CanEverRender() && UAssetManager::IsInitialized()) {
    TArray<FSoftObjectPath> Paths;
    auto AddIfPresent = [&Paths](const FString& Path) {
      if (!Path.IsEmpty()) Paths.AddUnique(FSoftObjectPath(Path));
    };
    AddIfPresent(MeshPath(*NewSpec));
    AddIfPresent(PedestalPath(*NewSpec));
    AddIfPresent(BodyMaterialPath(*NewSpec, Look));
    AddIfPresent(PedestalMaterialPath(*NewSpec, Look));
    AddIfPresent(ClipPath(*NewSpec, EClip::Idle));
    AddIfPresent(ClipPath(*NewSpec, EClip::LungeAttack));
    if (UmShowcase::HiPolyRequested()) {
      AddIfPresent(UmShowcase::HiPolyPath(*NewSpec->Key));
    }
    const uint64 Serial = LoadSerial[Side];
    const TWeakObjectPtr<AUmHeroShowcase> WeakThis(this);
    PendingLoad[Side] = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths, FStreamableDelegate::CreateLambda([WeakThis, Side, Serial, NewSpec, Look, FighterName]() {
          AUmHeroShowcase* Self = WeakThis.Get();
          if (!Self || Self->LoadSerial[Side] != Serial) return;
          Self->PendingLoad[Side].Reset();
          Self->ApplyLoadedHero(Side, NewSpec, Look, FighterName);
        }));
    if (PendingLoad[Side].IsValid() && !PendingLoad[Side]->HasLoadCompleted()) return;
    if (PendingLoad[Side].IsValid()) {
      PendingLoad[Side].Reset();
      if (Spec[Side] == NewSpec && SideLook[Side] == Look) return;
    }
  }
  ApplyLoadedHero(Side, NewSpec, Look, FighterName);
}

void AUmHeroShowcase::ApplyLoadedHero(int32 Side, const S08HeroesV2::FHeroSpec* NewSpec, ES08TeamSlot Look,
                                      const FString& FighterName) {
  if (Side < 0 || Side > 1) return;
  using namespace S08HeroesV2;
  EnsureTargets();
  Spec[Side] = nullptr;
  SideLook[Side] = Look;
  Body[Side]->SetSkeletalMeshAsset(nullptr);
  Base[Side]->SetStaticMesh(nullptr);
  Clip[Side] = EClip::None;
  TArray<TObjectPtr<UAnimSequenceBase>>& Clips = ClipsOf(Side);
  for (TObjectPtr<UAnimSequenceBase>& C : Clips) C = nullptr;
  if (NewSpec) {
    USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, *MeshPath(*NewSpec));
    UStaticMesh* Pedestal = LoadObject<UStaticMesh>(nullptr, *PedestalPath(*NewSpec));
    UMaterialInterface* BodyMi = LoadObject<UMaterialInterface>(nullptr, *BodyMaterialPath(*NewSpec, Look));
    UMaterialInterface* BaseMi = LoadObject<UMaterialInterface>(nullptr, *PedestalMaterialPath(*NewSpec, Look));
    if (Mesh && Mesh->GetSkeleton()) {
      for (const EClip C : {EClip::Idle, EClip::LungeAttack}) {
        UAnimSequenceBase* A = LoadObject<UAnimSequenceBase>(nullptr, *ClipPath(*NewSpec, C));
        Clips[static_cast<int32>(C)] = A && A->GetSkeleton() == Mesh->GetSkeleton() ? A : nullptr;
      }
      Spec[Side] = NewSpec;
      Body[Side]->SetSkeletalMeshAsset(Mesh);
      if (BodyMi) {
        for (int32 I = 0; I < Body[Side]->GetNumMaterials(); ++I) Body[Side]->SetMaterial(I, BodyMi);
      }
      Base[Side]->SetStaticMesh(Pedestal);
      if (BaseMi) {
        for (int32 I = 0; I < Base[Side]->GetNumMaterials(); ++I) Base[Side]->SetMaterial(I, BaseMi);
      }
      PlayClip(Side, EClip::Idle);
    } else {
      FS08Trace::Write(FString::Printf(TEXT("SHOWCASE side=%d hero=%s missing=%s"), Side, *FighterName, *MeshPath(*NewSpec)));
    }
  }
  // default: the static high-poly source in place of the skeletal figure (rollback -S08ShowcaseV2; no source = v2)
  UStaticMesh* Hi = nullptr;
  if (Spec[Side] && UmShowcase::HiPolyRequested()) {
    const FString HiPath = UmShowcase::HiPolyPath(*Spec[Side]->Key);
    Hi = HiPath.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *HiPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
    FS08Trace::Write(FString::Printf(TEXT("SHOWCASE side=%d hipoly=%s path=%s"), Side, Hi ? TEXT("1") : TEXT("missing"), *HiPath));
  }
  HiPoly[Side]->SetStaticMesh(Hi);
  HiPoly[Side]->EmptyOverrideMaterials();  // overrides survive SetStaticMesh: a previous hero's instances would stay
  if (Hi && Hi->GetPathName().Contains(TEXT("/HPLD/"))) {
    // the game material per Tripo part, in the side's team look (slot names MAT_tripo_part_N) - only for the HPLD bake;
    // a source with its own Tripo materials (Arthur HP2) keeps them (the old HPLD instances belong to another mesh)
    int32 Set = 0;
    for (int32 I = 0; I < Hi->GetStaticMaterials().Num(); ++I) {
      const FString Slot = Hi->GetStaticMaterials()[I].MaterialSlotName.ToString();
      int32 At = Slot.Find(TEXT("tripo_part_"));
      if (At == INDEX_NONE) continue;
      FString Part = Slot.Mid(At);
      int32 End = 11;
      while (End < Part.Len() && FChar::IsDigit(Part[End])) ++End;
      Part = Part.Left(End);
      if (UMaterialInterface* Mi = LoadObject<UMaterialInterface>(nullptr, *UmShowcase::HiPolyMaterialPath(*Spec[Side]->Key, Part, Look),
                                                                  nullptr, LOAD_NoWarn | LOAD_Quiet)) {
        HiPoly[Side]->SetMaterial(I, Mi);
        ++Set;
      }
    }
    FS08Trace::Write(FString::Printf(TEXT("SHOWCASE side=%d hipolyMaterials=%d/%d look=%s"), Side, Set,
                                     Hi->GetStaticMaterials().Num(), S08TeamSlotName(Look)));
  }
  HiPoly[Side]->SetVisibility(Hi != nullptr);
  Body[Side]->SetVisibility(Hi == nullptr);
  // the game pedestal with the team ring stays (blind round 1: the Tripo base had no team colour; it is cut off by
  // tools/art/showcase/clean_hipoly.py)
  Base[Side]->SetVisibility(Spec[Side] != nullptr);
  // SEL video showcase: when a hero has no HiPoly mesh and specifies showcaseVideoPath (and -S08ShowcaseV2 is not set),
  // open the looped muted MP4 via WmfMedia + UMediaPlayer/UMediaTexture and pause the 3D SceneCapture behind it.
  StopVideo(Side);
  if (Spec[Side] && Hi == nullptr && UmShowcase::HiPolyRequested()) {
    const FString RelVid = UmShowcase::VideoPath(*Spec[Side]->Key);
    const FString FullVid = UmShowcase::ResolveVideoFile(RelVid);
    if (!RelVid.IsEmpty() && !FullVid.IsEmpty()) {
      ActiveVideoRel[Side] = RelVid;
      if (FApp::CanEverRender()) {
        if (!VideoPlayer[Side]) {
          VideoPlayer[Side] = NewObject<UMediaPlayer>(this, *FString::Printf(TEXT("MP_Showcase%d"), Side));
          // AUD-P1-29: PlayOnOpen=false so playback starts only in HandleMediaOpened while bActive is true
          VideoPlayer[Side]->PlayOnOpen = false;
          VideoPlayer[Side]->SetLooping(true);
          VideoPlayer[Side]->SetNativeVolume(0.0f);
          if (Side == 0) {
            VideoPlayer[Side]->OnMediaOpened.AddUniqueDynamic(this, &AUmHeroShowcase::OnMediaOpened0);
            VideoPlayer[Side]->OnMediaOpenFailed.AddUniqueDynamic(this, &AUmHeroShowcase::OnMediaOpenFailed0);
          } else {
            VideoPlayer[Side]->OnMediaOpened.AddUniqueDynamic(this, &AUmHeroShowcase::OnMediaOpened1);
            VideoPlayer[Side]->OnMediaOpenFailed.AddUniqueDynamic(this, &AUmHeroShowcase::OnMediaOpenFailed1);
          }
        }
        if (!VideoTexture[Side]) {
          VideoTexture[Side] = NewObject<UMediaTexture>(this, *FString::Printf(TEXT("MT_Showcase%d"), Side));
          VideoTexture[Side]->AutoClear = true;
          VideoTexture[Side]->ClearColor = UUmHudTheme::Get().Color(TEXT("card.navy"));
          VideoTexture[Side]->AddressX = TA_Clamp;
          VideoTexture[Side]->AddressY = TA_Clamp;
          VideoTexture[Side]->NewStyleOutput = true;
          VideoTexture[Side]->SRGB = true;
          VideoTexture[Side]->SetMediaPlayer(VideoPlayer[Side]);
          VideoTexture[Side]->UpdateResource();
        }
        VideoPlayer[Side]->SetLooping(true);
        VideoPlayer[Side]->SetNativeVolume(0.0f);
        bUsingVideo[Side] = true;
        if (!VideoPlayer[Side]->OpenFile(FullVid)) {
          bUsingVideo[Side] = false;
          ActiveVideoRel[Side].Reset();
        }
      }
      FS08Trace::Write(FString::Printf(TEXT("SHOWCASE side=%d video=%s path=%s"), Side,
                                       bUsingVideo[Side] ? TEXT("1") : TEXT("headless"), *RelVid));
    } else if (!RelVid.IsEmpty()) {
      FS08Trace::Write(FString::Printf(TEXT("SHOWCASE side=%d video=missing path=%s"), Side, *RelVid));
    }
  }
  Capture[Side]->bCaptureEveryFrame = bActive && !(bUsingVideo[Side] && bVideoReady[Side]);
  RimLight[Side]->SetLightColor(S08TeamPalette::RingFill(Look));
  Frame(Side);
  TraceSide(Side);
}

void AUmHeroShowcase::Frame(int32 Side) {
  const FVector O = SideOrigin[Side];
  const float Scale = Spec[Side] ? S08HeroesV2::FigureScale(*Spec[Side]) : 1.0f;
  const float TopUU = (Spec[Side] ? Spec[Side]->BoundsTopUU : 55.0f) * Scale;
  const FRotator Yaw(0.0f, UmShowcase::FigureYawDeg(Side), 0.0f);
  for (USceneComponent* C : {static_cast<USceneComponent*>(Body[Side]), static_cast<USceneComponent*>(Base[Side])}) {
    C->SetRelativeLocation(O);
    C->SetRelativeRotation(Yaw);
    C->SetRelativeScale3D(FVector(Scale));
  }
  // the high-poly source: the same top height as the v2 figure (its bounds top incl. the weapon), the same facing
  // plus the glTF axis offset of the import (tuned on the live frame)
  if (UStaticMesh* Hi = HiPoly[Side]->GetStaticMesh()) {
    // seat the feet on the pedestal top; the figure keeps the v2 height from the pedestal top to the weapon tip
    const FBox HiBox = Hi->GetBoundingBox();
    const float PedTop = Base[Side]->GetStaticMesh() ? static_cast<float>(Base[Side]->GetStaticMesh()->GetBoundingBox().Max.Z) * Scale : 0.0f;
    const float HiH = FMath::Max(1.0f, static_cast<float>(HiBox.Max.Z - HiBox.Min.Z));
    const float S = FMath::Max(0.05f, (TopUU - PedTop) / HiH);
    HiPoly[Side]->SetRelativeLocation(O + FVector(0.0, 0.0, PedTop - HiBox.Min.Z * S));
    // measured on the live frames 2026-10-16: the imported source faces the camera at yaw 90 (180 = left profile,
    // 315 = back), so three quarters to the image right is 45 (side 0) and to the image left 135 (side 1)
    float HiYaw = Side == 0 ? HiPolyYawSide0Deg : HiPolyYawSide1Deg;
    if (Spec[Side] && Spec[Side]->Key.Equals(TEXT("KingArthur"), ESearchCase::CaseSensitive)) {
      const float Live = (Side == 0 ? CVarArthurYaw0 : CVarArthurYaw1).GetValueOnGameThread();
      HiYaw = Live >= 0.0f ? Live : (Side == 0 ? ArthurYawSide0Deg : ArthurYawSide1Deg);
    }
    HiPoly[Side]->SetRelativeRotation(FRotator(0.0f, HiYaw, 0.0f));
    HiPoly[Side]->SetRelativeScale3D(FVector(S));
  }
  // the wall: a plane (100 uu) stood up behind the figure, square to the camera axis, big enough to fill the frame
  Backdrop[Side]->SetRelativeLocation(O + FVector(TopUU * 2.2, 0.0, TopUU * 0.5));
  Backdrop[Side]->SetRelativeRotation(FRotator(90.0f, 0.0f, 0.0f));
  Backdrop[Side]->SetRelativeScale3D(FVector(TopUU * 0.09f, TopUU * 0.09f, 1.0f));
  // vertical FOV of the 2:3 target from the horizontal FOV
  const double HalfH = FMath::DegreesToRadians(CaptureFovDeg * 0.5);
  const double HalfV = FMath::Atan(FMath::Tan(HalfH) * double(UmShowcase::TargetH) / double(UmShowcase::TargetW));
  // Beowulf's upright sword sits in front of the figure and projects past the bounds-based framing.
  const bool bBeowulfShowcase = HiPoly[Side]->GetStaticMesh() && Spec[Side] && Spec[Side]->Key == TEXT("Beowulf");
  const double Margin = bBeowulfShowcase ? FrameMargin * 1.08 : FrameMargin;
  const double Dist = (TopUU * Margin * 0.5) / FMath::Tan(HalfV);
  const double CamZ = TopUU * CameraHeightK;
  const double AimZ = TopUU * 0.5;
  const FVector Cam = O + FVector(-Dist, 0.0, CamZ);
  const FVector Aim = O + FVector(0.0, 0.0, AimZ);
  Capture[Side]->PostProcessSettings.AutoExposureBias = ExposureBias;  // here too: a Live Coding patch re-tunes it
  Key[Side]->SetIntensity(KeyCandela);
  RimLight[Side]->SetIntensity(RimCandela);
  Fill[Side]->SetIntensity(FillCandela);
  Capture[Side]->SetRelativeLocation(Cam);
  Capture[Side]->SetRelativeRotation((Aim - Cam).Rotation());
  // key: front, high, from the outer side; rim: behind, high, from the inner side; fill: front low
  const double Sgn = Side == 0 ? -1.0 : 1.0;
  Key[Side]->SetRelativeLocation(O + FVector(-TopUU * 1.6, Sgn * TopUU * 1.2, TopUU * 1.7));
  RimLight[Side]->SetRelativeLocation(O + FVector(TopUU * 1.4, -Sgn * TopUU * 1.0, TopUU * 1.5));
  Fill[Side]->SetRelativeLocation(O + FVector(-TopUU * 2.0, -Sgn * TopUU * 0.6, TopUU * 0.3));
}

void AUmHeroShowcase::PlayClip(int32 Side, S08HeroesV2::EClip InClip) {
  using namespace S08HeroesV2;
  UAnimSequenceBase* Anim = ClipsOf(Side)[static_cast<int32>(InClip)].Get();
  if (!Anim) {
    if (InClip != EClip::Idle) PlayClip(Side, EClip::Idle);
    return;
  }
  Body[Side]->SetAnimationMode(EAnimationMode::AnimationSingleNode);
  Body[Side]->PlayAnimation(Anim, ClipLoops(InClip));
  Body[Side]->SetPlayRate(1.0f);
  Clip[Side] = InClip;
  const UWorld* W = GetWorld();
  ClipEndsAt[Side] = (W ? W->GetTimeSeconds() : 0.0) + Anim->GetPlayLength();
}

void AUmHeroShowcase::PlayLockIn(int32 Side) {
  if (Side < 0 || Side > 1 || !Spec[Side]) return;
  PlayClip(Side, S08HeroesV2::EClip::LungeAttack);
  const UWorld* W = GetWorld();
  PushStartedAt[Side] = W ? W->GetTimeSeconds() : 0.0;
  TraceSide(Side);
}

void AUmHeroShowcase::Tick(float DeltaSeconds) {
  Super::Tick(DeltaSeconds);
  const UWorld* W = GetWorld();
  if (!W) return;
  if (bActive && GFrameCounter > LastRequestFrame + 2) SetActive(false);  // no screen asked: the captures sleep
  for (int32 S = 0; S < 2; ++S) {  // live yaw tuning (um.Showcase.ArthurYaw*): re-frame when the value changes
    const float Live = (S == 0 ? CVarArthurYaw0 : CVarArthurYaw1).GetValueOnGameThread();
    if (Live != LastArthurYaw[S]) {
      LastArthurYaw[S] = Live;
      if (HiPoly[S]->GetStaticMesh()) Frame(S);
    }
  }
  for (int32 S = 0; S < 2; ++S) {
    if (bUsingVideo[S] && !bVideoReady[S] && VideoPlayer[S] && VideoTexture[S]) {
      if (VideoPlayer[S]->IsPlaying() && VideoTexture[S]->GetWidth() > 16 && VideoTexture[S]->GetHeight() > 16) {
        bVideoReady[S] = true;
        Capture[S]->bCaptureEveryFrame = false;
        FS08Trace::Write(FString::Printf(TEXT("SHOWCASE side=%d videoReady=1 size=%dx%d path=%s"), S,
                                         VideoTexture[S]->GetWidth(), VideoTexture[S]->GetHeight(), *ActiveVideoRel[S]));
      }
    }
    Capture[S]->FOVAngle = UmShowcase::PushFov(CaptureFovDeg, W->GetTimeSeconds() - PushStartedAt[S]);
    if (Clip[S] == S08HeroesV2::EClip::LungeAttack && W->GetTimeSeconds() >= ClipEndsAt[S]) {
      PlayClip(S, S08HeroesV2::EClip::Idle);
      TraceSide(S);
    }
  }
}

UTextureRenderTarget2D* AUmHeroShowcase::GetTarget(int32 Side) const { return Side >= 0 && Side < 2 ? Target[Side].Get() : nullptr; }
UTexture* AUmHeroShowcase::GetDisplayTexture(int32 Side) const {
  if (Side < 0 || Side > 1) return nullptr;
  if (bUsingVideo[Side] && bVideoReady[Side] && VideoTexture[Side]) return VideoTexture[Side].Get();
  return Target[Side].Get();
}
bool AUmHeroShowcase::IsUsingVideo(int32 Side) const { return Side >= 0 && Side < 2 && bUsingVideo[Side]; }
FString AUmHeroShowcase::GetVideoPath(int32 Side) const { return Side >= 0 && Side < 2 ? ActiveVideoRel[Side] : FString(); }
FString AUmHeroShowcase::GetHeroKey(int32 Side) const { return Side >= 0 && Side < 2 && Spec[Side] ? Spec[Side]->Key : FString(); }
bool AUmHeroShowcase::HasFigure(int32 Side) const { return Side >= 0 && Side < 2 && Spec[Side] != nullptr; }
const TCHAR* AUmHeroShowcase::GetClipName(int32 Side) const {
  return Side >= 0 && Side < 2 ? S08HeroesV2::ClipName(Clip[Side]) : TEXT("None");
}

void AUmHeroShowcase::TraceSide(int32 Side) const {
  FS08Trace::Write(FString::Printf(TEXT("SHOWCASE side=%d hero=%s look=%s clip=%s rt=%dx%d video=%d active=%d"), Side,
                                   Spec[Side] ? *Spec[Side]->Key : TEXT("none"), S08TeamSlotName(SideLook[Side]),
                                   S08HeroesV2::ClipName(Clip[Side]), UmShowcase::TargetW, UmShowcase::TargetH,
                                   bUsingVideo[Side] ? 1 : 0, bActive ? 1 : 0));
}
