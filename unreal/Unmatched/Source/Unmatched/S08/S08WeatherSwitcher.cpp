// In-Game Live Weather Switcher Bar, Console Commands, and Automated Live-Match Weather Sweep — see S08WeatherSwitcher.h.
#include "S08WeatherSwitcher.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "HAL/FileManager.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

#if !UE_BUILD_SHIPPING
#include "Components/AudioComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "InputCoreTypes.h"
#include "Misc/App.h"
#include "Misc/DateTime.h"
#include "S08AudioDirectorComponent.h"
#include "S08BoardActor.h"
#include "S08FlowGameMode.h"
#include "S08TraceLog.h"
#include "Styling/CoreStyle.h"
#include "UnrealClient.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SViewport.h"
#include "Widgets/Text/STextBlock.h"
#endif

// ---------------------------------------------------------------------------
// Pure world-free sweep step builder & telemetry JSON serializer
// ---------------------------------------------------------------------------

const TCHAR* S08WeatherSweepActionName(ES08WeatherSweepAction Action) {
  switch (Action) {
    case ES08WeatherSweepAction::DefaultResolved: return TEXT("default");
    case ES08WeatherSweepAction::FinalStand: return TEXT("final_stand");
    case ES08WeatherSweepAction::ForceThunder: return TEXT("force_thunder");
    case ES08WeatherSweepAction::ForceSpot: return TEXT("force_spot");
    case ES08WeatherSweepAction::ReducedMotion: return TEXT("reduced_motion");
    case ES08WeatherSweepAction::ModeOff: return TEXT("mode_off");
    case ES08WeatherSweepAction::RestoreAuto: return TEXT("restore_auto");
    default: return TEXT("preset");
  }
}

namespace S08WeatherSwitcher {

namespace {
FString SanitizeLabel(const FString& Raw) {
  FString Out;
  Out.Reserve(Raw.Len());
  for (const TCHAR C : Raw) {
    if (FChar::IsAlnum(C) || C == TEXT('-') || C == TEXT('_')) {
      Out.AppendChar(FChar::ToLower(C));
    } else {
      Out.AppendChar(TEXT('_'));
    }
  }
  return Out.IsEmpty() ? FString(TEXT("step")) : Out;
}

double Round3(float V) { return FMath::RoundToDouble(static_cast<double>(V) * 1000.0) / 1000.0; }
double Round2(float V) { return FMath::RoundToDouble(static_cast<double>(V) * 100.0) / 100.0; }
}  // namespace

FS08WeatherBarDockRect ComputeBarDockRect(float ViewportWidth, float ViewportHeight) {
  FS08WeatherBarDockRect R;
  // Verified free top strip at 1920x1080: x=290..1540 (clears UI-HUD-TOP x<=276 and UI-HUD-PANEL-OPP x>=1556),
  // y=12..68 (height <= 56 px, clears UI-HUD-PENDING/COMBAT y>=80 and UI-HUD-SLOT y>=84).
  const float SafeW = ViewportWidth > 320.0f ? ViewportWidth : 1920.0f;
  const float SafeH = ViewportHeight > 240.0f ? ViewportHeight : 1080.0f;
  R.Left = 290.0f;
  R.Top = 12.0f;
  const float MaxRight = FMath::Max(R.Left + 360.0f, SafeW - 380.0f);
  R.MaxWidth = FMath::Clamp(MaxRight - R.Left, 360.0f, 1250.0f);
  R.MaxHeight = FMath::Clamp(SafeH >= 720.0f ? 56.0f : 48.0f, 44.0f, 56.0f);
  return R;
}

bool BarFlagFromCommandLine(const TCHAR* CommandLine) {
  const TCHAR* Cmd = CommandLine ? CommandLine : FCommandLine::Get();
  return Cmd && FParse::Param(Cmd, SwitcherParam);
}

FString SweepDirFromCommandLine(const TCHAR* CommandLine) {
  const TCHAR* Cmd = CommandLine ? CommandLine : FCommandLine::Get();
  FString Dir;
  if (Cmd && FParse::Value(Cmd, SweepDirParam, Dir)) {
    Dir = Dir.TrimStartAndEnd().TrimQuotes();
    if (!Dir.IsEmpty()) {
      FPaths::NormalizeDirectoryName(Dir);
      if (FPaths::IsRelative(Dir)) Dir = FPaths::ConvertRelativePathToFull(Dir);
      return Dir;
    }
  }
  return FString();
}

float SweepStepSecondsFromCommandLine(const TCHAR* CommandLine) {
  const TCHAR* Cmd = CommandLine ? CommandLine : FCommandLine::Get();
  float Seconds = DefaultSweepStepSeconds;
  if (Cmd && FParse::Value(Cmd, SweepStepParam, Seconds) && FMath::IsFinite(Seconds)) {
    return FMath::Clamp(Seconds, 0.5f, 30.0f);
  }
  return DefaultSweepStepSeconds;
}

bool SweepExitOnDoneFromCommandLine(const TCHAR* CommandLine) {
  const TCHAR* Cmd = CommandLine ? CommandLine : FCommandLine::Get();
  return Cmd && FParse::Param(Cmd, SweepExitParam);
}

FString SelectMostIntensePreset(const FS08WeatherMapSpec& Map) {
  static const TCHAR* const Priority[] = {
      TEXT("thunderstorm"), TEXT("blizzard"),  TEXT("anomaly"),        TEXT("light_rain"),
      TEXT("snowfall"),     TEXT("heavy_fog"), TEXT("overcast_breeze"),
  };
  for (const TCHAR* Candidate : Priority) {
    if (Map.Allowed.Contains(Candidate)) return FString(Candidate);
  }
  if (!Map.DefaultPreset.IsEmpty() && Map.DefaultPreset != TEXT("clear")) return Map.DefaultPreset;
  for (const FString& P : Map.Allowed) {
    if (!P.IsEmpty() && P != TEXT("clear")) return P;
  }
  return TEXT("clear");
}

FString SelectThunderPreset(const FS08WeatherProfiles& Profiles, const FS08WeatherMapSpec& Map) {
  if (Map.Allowed.Contains(TEXT("thunderstorm"))) return TEXT("thunderstorm");
  for (const FString& AllowedId : Map.Allowed) {
    const FS08WeatherPresetSpec Resolved = Profiles.ResolveEffectivePreset(Map.Slug, AllowedId);
    if (Resolved.Lightning.bEnabled || Resolved.Lightning.bAllowAudioThunder) {
      return AllowedId;
    }
  }
  return SelectMostIntensePreset(Map);
}

FString SelectSpotPreset(const FS08WeatherProfiles& Profiles, const FS08WeatherMapSpec& Map) {
  static const TCHAR* const PreferredOrder[] = {
      TEXT("anomaly"), TEXT("blizzard"), TEXT("thunderstorm"), TEXT("heavy_fog"),
      TEXT("overcast_breeze"), TEXT("light_rain"), TEXT("snowfall"),
  };
  for (const TCHAR* Candidate : PreferredOrder) {
    if (!Map.Allowed.Contains(Candidate)) continue;
    const FS08WeatherPresetSpec Resolved = Profiles.ResolveEffectivePreset(Map.Slug, Candidate);
    if (!Resolved.Audio.Spots.IsEmpty()) return FString(Candidate);
  }
  for (const FString& AllowedId : Map.Allowed) {
    const FS08WeatherPresetSpec Resolved = Profiles.ResolveEffectivePreset(Map.Slug, AllowedId);
    if (!Resolved.Audio.Spots.IsEmpty()) return AllowedId;
  }
  return SelectMostIntensePreset(Map);
}

TArray<FS08WeatherSweepStep> BuildSweepSteps(const FS08WeatherProfiles& Profiles, const FString& MapSlug) {
  TArray<FS08WeatherSweepStep> Steps;
  const FS08WeatherMapSpec* MapPtr = Profiles.FindMap(MapSlug);
  FS08WeatherMapSpec FallbackMap;
  if (!MapPtr) {
    FallbackMap.Slug = MapSlug.TrimStartAndEnd().ToLower();
    FallbackMap.DefaultPreset = TEXT("clear");
    FallbackMap.Allowed = {TEXT("clear")};
    MapPtr = &FallbackMap;
  }
  const FS08WeatherMapSpec& Map = *MapPtr;

  auto Push = [&Steps](FS08WeatherSweepStep Step) {
    Step.Index = Steps.Num();
    Step.Label = SanitizeLabel(Step.Label);
    Steps.Add(MoveTemp(Step));
  };

  // 1) Initial match-resolved default weather (GameId|MapSlug).
  {
    FS08WeatherSweepStep S;
    S.Action = ES08WeatherSweepAction::DefaultResolved;
    S.Label = TEXT("default");
    Push(MoveTemp(S));
  }

  // 2) Every single preset in Map.Allowed[] (including anomaly if allowed), plus clear if absent.
  TArray<FString> PresetSequence;
  for (const FString& AllowedId : Map.Allowed) {
    const FString Lower = AllowedId.TrimStartAndEnd().ToLower();
    if (!Lower.IsEmpty()) PresetSequence.AddUnique(Lower);
  }
  if (!PresetSequence.Contains(TEXT("clear"))) {
    PresetSequence.Add(TEXT("clear"));
  }
  for (const FString& PresetId : PresetSequence) {
    FS08WeatherSweepStep S;
    S.Action = ES08WeatherSweepAction::Preset;
    S.Label = PresetId == TEXT("clear") ? FString(TEXT("clear")) : (TEXT("preset-") + PresetId);
    S.PresetId = PresetId;
    Push(MoveTemp(S));
  }

  const FString IntensePreset = SelectMostIntensePreset(Map);
  const FString ThunderPreset = SelectThunderPreset(Profiles, Map);
  const FString SpotPreset = SelectSpotPreset(Profiles, Map);

  // 3) FinalStand=1 on most intense weather preset (+20% escalation).
  {
    FS08WeatherSweepStep S;
    S.Action = ES08WeatherSweepAction::FinalStand;
    S.Label = TEXT("final_stand-") + IntensePreset;
    S.PresetId = IntensePreset;
    S.bFinalStand = true;
    Push(MoveTemp(S));
  }

  // 4) ForceThunder on storm/thunder-capable preset (visual flash + delayed thunder + subtitle).
  {
    FS08WeatherSweepStep S;
    S.Action = ES08WeatherSweepAction::ForceThunder;
    S.Label = TEXT("force_thunder-") + ThunderPreset;
    S.PresetId = ThunderPreset;
    S.bTriggerThunder = true;
    Push(MoveTemp(S));
  }

  // 5) ForceSpot trigger (audio.spots playback with enclosure LPF).
  {
    FS08WeatherSweepStep S;
    S.Action = ES08WeatherSweepAction::ForceSpot;
    S.Label = TEXT("force_spot-") + SpotPreset;
    S.PresetId = SpotPreset;
    S.bTriggerSpot = true;
    Push(MoveTemp(S));
  }

  // 6) ReducedMotion=1 on storm/active preset + forced thunder check (flash==0, flicker==1.0, thunder audio ok).
  {
    FS08WeatherSweepStep S;
    S.Action = ES08WeatherSweepAction::ReducedMotion;
    S.Label = TEXT("reduced_motion-") + ThunderPreset;
    S.PresetId = ThunderPreset;
    S.bReducedMotion = true;
    S.bTriggerThunder = true;
    Push(MoveTemp(S));
  }

  // 7) WeatherMode=off (smooth fade-out to 0 emitters & 0 weather beds).
  {
    FS08WeatherSweepStep S;
    S.Action = ES08WeatherSweepAction::ModeOff;
    S.Label = TEXT("mode_off");
    S.PresetId = TEXT("clear");
    S.bModeOff = true;
    Push(MoveTemp(S));
  }

  // 8) Restore WeatherMode=auto (clean recovery without restart).
  {
    FS08WeatherSweepStep S;
    S.Action = ES08WeatherSweepAction::RestoreAuto;
    S.Label = TEXT("restore_auto");
    S.bRestoreAuto = true;
    Push(MoveTemp(S));
  }

  return Steps;
}

FString SerializeSweepTelemetryJson(const FS08WeatherSweepReport& Report) {
  TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
  Root->SetStringField(TEXT("schema"), TelemetrySchema);
  Root->SetStringField(TEXT("map"), Report.MapSlug);
  Root->SetStringField(TEXT("enclosure"), Report.Enclosure);
  Root->SetStringField(TEXT("gameId"), Report.GameId);
  Root->SetNumberField(TEXT("stepSeconds"), Round2(Report.StepSeconds));
  Root->SetNumberField(TEXT("totalSteps"), Report.TotalSteps);
  Root->SetNumberField(TEXT("completedSteps"), Report.Steps.Num());
  Root->SetBoolField(TEXT("completed"), Report.bCompleted);
  Root->SetNumberField(TEXT("startedAtS"), Round2(Report.StartedAtS));
  Root->SetNumberField(TEXT("finishedAtS"), Round2(Report.FinishedAtS));

  TArray<TSharedPtr<FJsonValue>> AllowedArr;
  for (const FString& P : Report.AllowedPresets) {
    AllowedArr.Add(MakeShared<FJsonValueString>(P));
  }
  Root->SetArrayField(TEXT("allowedPresets"), AllowedArr);

  TArray<TSharedPtr<FJsonValue>> StepsArr;
  for (const FS08WeatherSweepRecord& R : Report.Steps) {
    TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
    Obj->SetNumberField(TEXT("index"), R.Index);
    Obj->SetStringField(TEXT("label"), R.Label);
    Obj->SetStringField(TEXT("action"), R.Action);
    Obj->SetStringField(TEXT("preset"), R.Preset);
    Obj->SetStringField(TEXT("source"), R.Source);
    Obj->SetStringField(TEXT("enclosure"), R.Enclosure);
    Obj->SetNumberField(TEXT("intensity"), Round3(R.Intensity));
    Obj->SetNumberField(TEXT("blendAlpha"), Round3(R.BlendAlpha));
    Obj->SetNumberField(TEXT("emitters"), R.Emitters);
    Obj->SetNumberField(TEXT("liveParticles"), R.LiveParticles);
    Obj->SetNumberField(TEXT("canopyEmitters"), R.CanopyEmitters);
    Obj->SetNumberField(TEXT("flash"), Round3(R.Flash));
    Obj->SetNumberField(TEXT("peakFlash"), Round3(R.PeakFlash));
    Obj->SetNumberField(TEXT("endFlash"), Round3(R.EndFlash));
    Obj->SetNumberField(TEXT("lanternFlickerMul"), Round3(R.LanternFlickerMul));
    Obj->SetBoolField(TEXT("lpfEnabled"), R.bLpfEnabled);
    Obj->SetNumberField(TEXT("lpfHz"), Round2(R.LpfHz));
    Obj->SetNumberField(TEXT("weatherBedsPlaying"), R.WeatherBedsPlaying);
    TArray<TSharedPtr<FJsonValue>> BedArr;
    for (const FString& Bed : R.WeatherBedIds) {
      BedArr.Add(MakeShared<FJsonValueString>(Bed));
    }
    Obj->SetArrayField(TEXT("weatherBedIds"), BedArr);
    Obj->SetBoolField(TEXT("reducedMotion"), R.bReducedMotion);
    Obj->SetBoolField(TEXT("finalStand"), R.bFinalStand);
    Obj->SetBoolField(TEXT("thunderTriggered"), R.bThunderTriggered);
    Obj->SetStringField(TEXT("thunderBank"), R.ThunderBank);
    Obj->SetNumberField(TEXT("thunderDelayMs"), R.ThunderDelayMs);
    Obj->SetBoolField(TEXT("thunderSubtitleEmitted"), R.bThunderSubtitleEmitted);
    Obj->SetBoolField(TEXT("spotTriggered"), R.bSpotTriggered);
    Obj->SetStringField(TEXT("spotBank"), R.SpotBank);
    Obj->SetNumberField(TEXT("fps"), Round2(R.Fps));
    Obj->SetNumberField(TEXT("frameMs"), Round2(R.FrameMs));
    Obj->SetStringField(TEXT("matchStage"), R.MatchStage);
    Obj->SetNumberField(TEXT("turnNumber"), R.TurnNumber);
    Obj->SetBoolField(TEXT("inCombat"), R.bInCombat);
    Obj->SetStringField(TEXT("screenshot"), R.Screenshot);
    Obj->SetBoolField(TEXT("screenshotSaved"), R.bScreenshotSaved);
    StepsArr.Add(MakeShared<FJsonValueObject>(Obj));
  }
  Root->SetArrayField(TEXT("steps"), StepsArr);

  FString OutJson;
  const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
  FJsonSerializer::Serialize(Root, Writer);
  return OutJson;
}

FString FormatSweepStepTraceLine(const FS08WeatherSweepRecord& R, int32 TotalSteps) {
  return FString::Printf(
      TEXT("WEATHER-SWEEP step=%d/%d label=%s preset=%s enc=%s int=%.2f blend=%.2f emitters=%d live=%d canopy=%d ")
      TEXT("flash=%.3f flicker=%.2f lpf=%d:%.0f beds=%d rm=%d final=%d thunder=%d spot=%d fps=%.1f frameMs=%.2f ")
      TEXT("stage=%s turn=%d combat=%d shot=%s saved=%d"),
      R.Index + 1, FMath::Max(1, TotalSteps), *R.Label, *R.Preset, *R.Enclosure, R.Intensity, R.BlendAlpha, R.Emitters,
      R.LiveParticles, R.CanopyEmitters, R.Flash, R.LanternFlickerMul, R.bLpfEnabled ? 1 : 0, R.LpfHz,
      R.WeatherBedsPlaying, R.bReducedMotion ? 1 : 0, R.bFinalStand ? 1 : 0, R.bThunderTriggered ? 1 : 0,
      R.bSpotTriggered ? 1 : 0, R.Fps, R.FrameMs, *R.MatchStage, R.TurnNumber, R.bInCombat ? 1 : 0,
      R.Screenshot.IsEmpty() ? TEXT("-") : *R.Screenshot, R.bScreenshotSaved ? 1 : 0);
}

}  // namespace S08WeatherSwitcher

// ---------------------------------------------------------------------------
// Dev-only Interactive Slate Switcher Bar, Console Commands, and Live Sweep
// ---------------------------------------------------------------------------
#if !UE_BUILD_SHIPPING

namespace S08WeatherSwitcherUi {

const FLinearColor PanelBg(0.025f, 0.036f, 0.058f, 0.88f);
const FLinearColor PanelOutline(0.24f, 0.54f, 0.84f, 0.55f);
const FLinearColor ChipIdleBg(0.09f, 0.12f, 0.18f, 0.92f);
const FLinearColor ChipActiveBg(0.16f, 0.48f, 0.78f, 0.96f);
const FLinearColor ChipWarnBg(0.76f, 0.42f, 0.10f, 0.95f);
const FLinearColor ChipDangerBg(0.68f, 0.18f, 0.22f, 0.95f);
const FLinearColor ChipGoBg(0.14f, 0.54f, 0.34f, 0.95f);
const FLinearColor ChipOffBg(0.26f, 0.20f, 0.24f, 0.95f);
const FLinearColor TextPrimary(0.93f, 0.95f, 0.99f, 1.0f);
const FLinearColor TextAccent(0.46f, 0.82f, 1.0f, 1.0f);
const FLinearColor TextGold(1.0f, 0.80f, 0.36f, 1.0f);
const FLinearColor TextDim(0.64f, 0.70f, 0.80f, 1.0f);

FSlateFontInfo Font(int32 Size, bool bBold = false) {
  return FCoreStyle::GetDefaultFontStyle(bBold ? "Bold" : "Regular", Size);
}

const FButtonStyle& TransparentChipStyle() {
  static bool bInit = false;
  static FButtonStyle Style;
  if (!bInit) {
    bInit = true;
    const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
    FSlateBrush Normal = *White;
    Normal.TintColor = FSlateColor(FLinearColor(1.0f, 1.0f, 1.0f, 0.0f));
    FSlateBrush Hovered = *White;
    Hovered.TintColor = FSlateColor(FLinearColor(1.0f, 1.0f, 1.0f, 0.14f));
    FSlateBrush Pressed = *White;
    Pressed.TintColor = FSlateColor(FLinearColor(1.0f, 1.0f, 1.0f, 0.26f));
    Style.SetNormal(Normal);
    Style.SetHovered(Hovered);
    Style.SetPressed(Pressed);
    Style.SetDisabled(Normal);
    Style.SetNormalPadding(FMargin(0.0f));
    Style.SetPressedPadding(FMargin(0.0f, 1.0f, 0.0f, 0.0f));
  }
  return Style;
}

FString ShortPresetLabel(const FString& PresetId) {
  if (PresetId == TEXT("overcast_breeze")) return TEXT("breeze");
  if (PresetId == TEXT("light_rain")) return TEXT("rain");
  if (PresetId == TEXT("thunderstorm")) return TEXT("storm");
  if (PresetId == TEXT("heavy_fog")) return TEXT("fog");
  if (PresetId == TEXT("snowfall")) return TEXT("snow");
  if (PresetId == TEXT("blizzard")) return TEXT("blizzard");
  if (PresetId == TEXT("anomaly")) return TEXT("anomaly");
  return PresetId;
}

FString StageName(ES08Stage Stage, bool bBench) {
  if (bBench) return TEXT("Bench");
  switch (Stage) {
    case ES08Stage::Boot: return TEXT("Boot");
    case ES08Stage::Login: return TEXT("Login");
    case ES08Stage::Lobby: return TEXT("Lobby");
    case ES08Stage::Room: return TEXT("Room");
    case ES08Stage::Started: return TEXT("Started");
    case ES08Stage::Failed: return TEXT("Failed");
    default: return TEXT("Unknown");
  }
}

TWeakObjectPtr<AS08FlowGameMode> GActiveWeatherGameMode;

FAutoConsoleCommand GS08WeatherCommand(
    TEXT("s08.Weather"),
    TEXT("Live Weather Switcher: s08.Weather [next|prev|clear|off|auto|<preset>|rm=0|1|final=0|1|thunder|spot|bar=0|1|sweep|status]"),
    FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args) {
      AS08FlowGameMode* GM = GActiveWeatherGameMode.Get();
      if (!GM) {
        UE_LOG(LogTemp, Warning, TEXT("s08.Weather: no active AS08FlowGameMode"));
        return;
      }
      FString Reply;
      GM->ExecuteWeatherConsoleCommand(Args, Reply);
      if (!Reply.IsEmpty()) {
        UE_LOG(LogTemp, Display, TEXT("s08.Weather: %s"), *Reply);
        FS08Trace::Write(TEXT("WEATHER-CMD ") + Reply);
      }
    }));

FAutoConsoleCommand GS08WeatherBarCommand(
    TEXT("s08.WeatherBar"),
    TEXT("Toggle or set the In-Game Weather Switcher Bar: s08.WeatherBar [0|1|toggle]"),
    FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args) {
      AS08FlowGameMode* GM = GActiveWeatherGameMode.Get();
      if (!GM) {
        UE_LOG(LogTemp, Warning, TEXT("s08.WeatherBar: no active AS08FlowGameMode"));
        return;
      }
      TArray<FString> Forward;
      if (Args.IsEmpty()) {
        Forward.Add(TEXT("bar=toggle"));
      } else {
        const FString V = Args[0].TrimStartAndEnd().ToLower();
        Forward.Add(TEXT("bar=") + V);
      }
      FString Reply;
      GM->ExecuteWeatherConsoleCommand(Forward, Reply);
      if (!Reply.IsEmpty()) {
        UE_LOG(LogTemp, Display, TEXT("s08.WeatherBar: %s"), *Reply);
        FS08Trace::Write(TEXT("WEATHER-CMD ") + Reply);
      }
    }));

}  // namespace S08WeatherSwitcherUi

// ---------------------------------------------------------------------------
// SS08WeatherSwitcherBar
// ---------------------------------------------------------------------------

void SS08WeatherSwitcherBar::Construct(const FArguments& InArgs, FS08WeatherSwitcherBarCallbacks InCallbacks,
                                       const FS08WeatherBarDockRect& InDockRect) {
  using namespace S08WeatherSwitcherUi;
  Callbacks = MoveTemp(InCallbacks);

  // BUG-LIVE-08: compact 2-row horizontal top-strip layout (<= 56 px tall, x=290..1540, y=12..68)
  // guaranteeing zero overlap with UI-HUD-TOP, UI-HUD-SLOT, UI-HUD-PENDING, UI-HUD-COMBAT, and UI-HUD-PANEL-OPP.
  TSharedRef<SHorizontalBox> HeaderRow =
      SNew(SHorizontalBox) +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 6.0f, 0.0f)[
          SNew(SBorder)
              .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
              .BorderBackgroundColor(FLinearColor(0.14f, 0.34f, 0.58f, 0.92f))
              .Padding(FMargin(5.0f, 1.0f))[
                  SNew(STextBlock).Font(Font(8, true)).ColorAndOpacity(TextPrimary).Text(
                      FText::FromString(TEXT("WEATHER [F8]")))]] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 6.0f, 0.0f)[
          SAssignNew(SweepBadgeText, STextBlock)
              .Font(Font(8, true))
              .ColorAndOpacity(TextGold)
              .Visibility(EVisibility::Collapsed)] +
      SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)[
          SAssignNew(StatusText, STextBlock)
              .Font(Font(8))
              .ColorAndOpacity(TextPrimary)
              .AutoWrapText(false)
              .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
              .Text(FText::FromString(TEXT("Waiting for live board...")))] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6.0f, 0.0f, 0.0f, 0.0f)[
          SAssignNew(NoteText, STextBlock)
              .Font(Font(8))
              .ColorAndOpacity(TextDim)
              .Text(FText::GetEmpty())] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6.0f, 0.0f, 0.0f, 0.0f)[
          MakeChipButton(TEXT("x"), TEXT("Hide Weather Switcher bar (F8 toggles)"),
                         []() { return ChipIdleBg; }, []() { return TextDim; },
                         [this]() {
                           if (Callbacks.OnClose) Callbacks.OnClose();
                         })];

  TSharedRef<SHorizontalBox> ControlsRow =
      SNew(SHorizontalBox) +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 3.0f, 0.0f)[
          MakeChipButton(
              TEXT("RM"), TEXT("Toggle Reduced Motion override (flash==0, flicker==1.0, reduced particles)"),
              [this]() { return Snapshot.Stats.bReducedMotion ? ChipWarnBg : ChipIdleBg; },
              []() { return TextPrimary; },
              [this]() {
                if (Callbacks.OnToggleReducedMotion) Callbacks.OnToggleReducedMotion();
              })] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 3.0f, 0.0f)[
          MakeChipButton(
              TEXT("Final"), TEXT("Toggle Final Stand escalation (+20% weather intensity)"),
              [this]() { return Snapshot.Stats.bFinalStand ? ChipDangerBg : ChipIdleBg; },
              []() { return TextPrimary; },
              [this]() {
                if (Callbacks.OnToggleFinalStand) Callbacks.OnToggleFinalStand();
              })] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 3.0f, 0.0f)[
          MakeChipButton(
              TEXT("* Thunder"), TEXT("Force immediate lightning flash + delayed thunder + subtitle"),
              []() { return FLinearColor(0.22f, 0.30f, 0.54f, 0.94f); },
              []() { return TextGold; },
              [this]() {
                if (Callbacks.OnForceThunder) Callbacks.OnForceThunder();
              })] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 3.0f, 0.0f)[
          MakeChipButton(
              TEXT("~ Spot"), TEXT("Force next weather audio spot with enclosure LPF"),
              []() { return FLinearColor(0.16f, 0.32f, 0.42f, 0.94f); },
              []() { return TextAccent; },
              [this]() {
                if (Callbacks.OnForceSpot) Callbacks.OnForceSpot();
              })] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
          SNew(SBorder)
              .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
              .BorderBackgroundColor_Lambda([this]() {
                return FSlateColor(Snapshot.bSweepRunning ? ChipWarnBg : ChipGoBg);
              })
              .Padding(0.0f)[
                  SNew(SButton)
                      .ButtonStyle(&TransparentChipStyle())
                      .ContentPadding(FMargin(6.0f, 1.5f))
                      .ToolTipText(FText::FromString(
                          TEXT("Start / stop automated step-through of every weather parameter in this live match")))
                      .OnClicked_Lambda([this]() {
                        if (Callbacks.OnToggleSweep) Callbacks.OnToggleSweep();
                        return FReply::Handled();
                      })[
                          SNew(STextBlock)
                              .Font(Font(8, true))
                              .ColorAndOpacity(TextPrimary)
                              .Text_Lambda([this]() {
                                return FText::FromString(Snapshot.bSweepRunning ? TEXT("Stop Sweep")
                                                                                : TEXT("> Sweep All"));
                              })]]];

  TSharedRef<SHorizontalBox> BottomRow =
      SNew(SHorizontalBox) +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SAssignNew(PresetRow, SHorizontalBox)] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4.0f, 0.0f, 5.0f, 0.0f)[
          SNew(SBox).WidthOverride(1.0f).HeightOverride(14.0f)[
              SNew(SBorder)
                  .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                  .BorderBackgroundColor(PanelOutline)]] +
      SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ControlsRow];

  ChildSlot[
      SNew(SBox)
          .MaxDesiredWidth(InDockRect.MaxWidth)
          .MaxDesiredHeight(InDockRect.MaxHeight)
          .Clipping(EWidgetClipping::ClipToBounds)[
              SAssignNew(PanelFrame, SBorder)
                  .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                  .BorderBackgroundColor(PanelOutline)
                  .Padding(FMargin(1.0f))[
                      SNew(SBorder)
                          .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                          .BorderBackgroundColor(PanelBg)
                          .Padding(FMargin(6.0f, 3.0f))[
                              SNew(SVerticalBox) +
                              SVerticalBox::Slot().AutoHeight().Padding(0.0f, 0.0f, 0.0f, 2.0f)[HeaderRow] +
                              SVerticalBox::Slot().AutoHeight()[BottomRow]]]]];

  RebuildPresetRow();
}

TSharedRef<SWidget> SS08WeatherSwitcherBar::MakeChipButton(const FString& Label, const FString& ToolTip,
                                                           TFunction<FLinearColor()> BgColorFn,
                                                           TFunction<FLinearColor()> TextColorFn,
                                                           TFunction<void()> OnClick) {
  using namespace S08WeatherSwitcherUi;
  return SNew(SBorder)
      .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
      .BorderBackgroundColor_Lambda([BgColorFn]() { return FSlateColor(BgColorFn ? BgColorFn() : ChipIdleBg); })
      .Padding(0.0f)[
          SNew(SButton)
              .ButtonStyle(&TransparentChipStyle())
              .ContentPadding(FMargin(5.0f, 1.5f))
              .ToolTipText(FText::FromString(ToolTip))
              .OnClicked_Lambda([OnClick]() {
                if (OnClick) OnClick();
                return FReply::Handled();
              })[
                  SNew(STextBlock)
                      .Font(Font(8, true))
                      .ColorAndOpacity_Lambda(
                          [TextColorFn]() { return FSlateColor(TextColorFn ? TextColorFn() : TextPrimary); })
                      .Text(FText::FromString(Label))]];
}

void SS08WeatherSwitcherBar::RebuildPresetRow() {
  using namespace S08WeatherSwitcherUi;
  if (!PresetRow.IsValid()) return;
  PresetRow->ClearChildren();

  PresetRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 3.0f, 0.0f)[MakeChipButton(
      TEXT("< Prev"), TEXT("Cycle to previous weather preset"), []() { return ChipIdleBg; },
      []() { return TextPrimary; },
      [this]() {
        if (Callbacks.OnCyclePreset) Callbacks.OnCyclePreset(-1);
      })];
  PresetRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 3.0f, 0.0f)[MakeChipButton(
      TEXT("Next >"), TEXT("Cycle to next weather preset"), []() { return ChipIdleBg; },
      []() { return TextPrimary; },
      [this]() {
        if (Callbacks.OnCyclePreset) Callbacks.OnCyclePreset(+1);
      })];

  TArray<FString> Chips = Snapshot.Stats.AllowedPresets;
  if (!Chips.Contains(TEXT("clear"))) Chips.Add(TEXT("clear"));
  Chips.Add(TEXT("off"));
  Chips.Add(TEXT("auto"));

  for (const FString& Id : Chips) {
    const FString Captured = Id;
    const FString Display = ShortPresetLabel(Id);
    const FString Tip = Id == TEXT("auto") ? FString(TEXT("Restore match deterministic auto weather"))
                        : Id == TEXT("off") ? FString(TEXT("Disable weather smoothly (0 emitters, 0 beds)"))
                                            : FString::Printf(TEXT("Switch live weather to '%s'"), *Id);
    PresetRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.0f, 0.0f, 3.0f, 0.0f)[MakeChipButton(
        Display, Tip,
        [this, Captured]() {
          if (Captured == TEXT("off")) {
            return Snapshot.Stats.bDisabled ? ChipOffBg : ChipIdleBg;
          }
          if (Captured == TEXT("auto")) {
            const bool bAuto = !Snapshot.Stats.bDisabled &&
                               (Snapshot.Stats.Source == TEXT("auto-seed") || Snapshot.Stats.Source == TEXT("default"));
            return bAuto ? ChipGoBg : ChipIdleBg;
          }
          return (!Snapshot.Stats.bDisabled && Snapshot.Stats.PresetId == Captured) ? ChipActiveBg : ChipIdleBg;
        },
        []() { return TextPrimary; },
        [this, Captured]() {
          if (Callbacks.OnSelectPreset) Callbacks.OnSelectPreset(Captured);
        })];
  }
}

void SS08WeatherSwitcherBar::UpdateSnapshot(const FS08WeatherSwitcherBarSnapshot& InSnapshot) {
  Snapshot = InSnapshot;
  const FString Sig = Snapshot.Stats.MapSlug + TEXT("|") + FString::Join(Snapshot.Stats.AllowedPresets, TEXT(","));
  if (Sig != BuiltMapSignature) {
    BuiltMapSignature = Sig;
    RebuildPresetRow();
  }
  if (StatusText.IsValid()) {
    const FS08WeatherLiveStats& S = Snapshot.Stats;
    const FString LpfStr = S.bLpfEnabled ? FString::Printf(TEXT("%.0fHz"), S.LpfCutoffHz) : FString(TEXT("off"));
    const FString ThStr = S.ThunderTriggerCount > 0
                              ? FString::Printf(TEXT("%d(%dms)"), S.ThunderTriggerCount, S.LastThunderDelayMs)
                              : FString(TEXT("0"));
    const FString Line = FString::Printf(
        TEXT("%s | %s | %s | Int %.2f | LPF %s | P %d (E%d/C%d) | Th %s | RM %d | FS %d | %.0f FPS"),
        S.MapSlug.IsEmpty() ? TEXT("-") : *S.MapSlug, S08WeatherEnclosureName(S.Enclosure),
        S.PresetId.IsEmpty() ? TEXT("clear") : *S.PresetId, S.EffectiveIntensity, *LpfStr, S.LiveParticleCount,
        S.EmitterCount, S.CanopyEmitterCount, *ThStr, S.bReducedMotion ? 1 : 0, S.bFinalStand ? 1 : 0, Snapshot.Fps);
    StatusText->SetText(FText::FromString(Line));
  }
  if (SweepBadgeText.IsValid()) {
    if (Snapshot.bSweepRunning) {
      SweepBadgeText->SetText(FText::FromString(FString::Printf(
          TEXT("SWEEP %d/%d: %s"), Snapshot.SweepStepIndex + 1, FMath::Max(1, Snapshot.SweepTotalSteps),
          *Snapshot.SweepStepLabel)));
      SweepBadgeText->SetVisibility(EVisibility::HitTestInvisible);
    } else {
      SweepBadgeText->SetVisibility(EVisibility::Collapsed);
    }
  }
  if (NoteText.IsValid()) {
    if (Snapshot.bSweepRunning) {
      NoteText->SetText(FText::FromString(FString::Printf(TEXT("Beds %d"), Snapshot.WeatherBedsPlaying)));
    } else {
      NoteText->SetText(FText::FromString(Snapshot.LastActionNote));
    }
  }
}

bool SS08WeatherSwitcherBar::ContainsViewportPoint(float ViewportX, float ViewportY) const {
  if (!PanelFrame.IsValid() || GetVisibility() == EVisibility::Collapsed) return false;
  if (PanelFrame->IsHovered()) return true;
  if (!GEngine || !GEngine->GameViewport) return false;
  const FGeometry& Geo = PanelFrame->GetCachedGeometry();
  const FVector2D Size = Geo.GetLocalSize();
  if (Size.X <= 1.0 || Size.Y <= 1.0) return false;
  FVector2D ViewportPx(0.0, 0.0);
  GEngine->GameViewport->GetViewportSize(ViewportPx);
  if (ViewportPx.X <= 1.0 || ViewportPx.Y <= 1.0) return false;
  const TSharedPtr<SViewport> VpWidget = GEngine->GameViewport->GetGameViewportWidget();
  if (!VpWidget.IsValid()) return false;
  const FGeometry& VpGeo = VpWidget->GetCachedGeometry();
  const FVector2D VpAbsSize = VpGeo.GetAbsoluteSize();
  if (VpAbsSize.X <= 1.0 || VpAbsSize.Y <= 1.0) return false;
  const FVector2D TopLeft = (FVector2D(Geo.GetAbsolutePosition()) - FVector2D(VpGeo.GetAbsolutePosition())) *
                            (ViewportPx / VpAbsSize);
  const FVector2D BotRight =
      (FVector2D(Geo.GetAbsolutePosition() + Geo.GetAbsoluteSize()) - FVector2D(VpGeo.GetAbsolutePosition())) *
      (ViewportPx / VpAbsSize);
  return ViewportX >= TopLeft.X && ViewportX <= BotRight.X && ViewportY >= TopLeft.Y && ViewportY <= BotRight.Y;
}

// ---------------------------------------------------------------------------
// FS08WeatherPlaytestSweep
// ---------------------------------------------------------------------------

void FS08WeatherPlaytestSweep::ResetRunState() {
  bRunning = false;
  bCompleted = false;
  ReadyAtElapsed = -1.0f;
  CurrentIndex = -1;
  StepElapsed = 0.0f;
  bStepActionTriggered = false;
  TicksSinceTrigger = 0;
  bStepShotRequested = false;
  StepShotRequestedAt = -1.0f;
  StepShotFile.Reset();
  StepShotAbsPath.Reset();
  StepStartThunderCount = 0;
  StepStartSpotCount = 0;
  StepPeakFlash = 0.0f;
  bStepThunderSubtitle = false;
  StepFrameMsSum = 0.0;
  StepFrameCount = 0;
  TelemetryRefreshAccum = 0.0f;
  CachedLiveStats = FS08WeatherLiveStats();
  Steps.Reset();
  Report = FS08WeatherSweepReport();
}

// ---------------------------------------------------------------------------
// AS08FlowGameMode Weather Switcher integration
// ---------------------------------------------------------------------------

void AS08FlowGameMode::InitWeatherSwitcher() {
  WeatherSwitcher = MakeShared<FS08WeatherSwitcherSession>();
  S08WeatherSwitcherUi::GActiveWeatherGameMode = this;

  FS08WeatherSwitcherSession& S = *WeatherSwitcher;
  S.bBarVisible = S08WeatherSwitcher::BarFlagFromCommandLine();
  S.Sweep.OutputDir = S08WeatherSwitcher::SweepDirFromCommandLine();
  S.Sweep.StepSeconds = S08WeatherSwitcher::SweepStepSecondsFromCommandLine();
  S.Sweep.bExitOnDone = S08WeatherSwitcher::SweepExitOnDoneFromCommandLine();
  S.Sweep.bArmedFromCli = !S.Sweep.OutputDir.IsEmpty();

  if (S.bBarVisible || S.Sweep.bArmedFromCli) {
    FS08Trace::Write(FString::Printf(TEXT("WEATHER-SWITCHER init bar=%d sweepArmed=%d stepS=%.2f dir=%s"),
                                     S.bBarVisible ? 1 : 0, S.Sweep.bArmedFromCli ? 1 : 0, S.Sweep.StepSeconds,
                                     S.Sweep.OutputDir.IsEmpty() ? TEXT("-") : *S.Sweep.OutputDir));
  }
  if (S.bBarVisible) {
    SetWeatherSwitcherVisible(true);
  }
}

void AS08FlowGameMode::ShutdownWeatherSwitcher() {
  if (WeatherSwitcher.IsValid()) {
    FS08WeatherSwitcherSession& S = *WeatherSwitcher;
    if ((S.Sweep.bRunning || S.Sweep.bCompleted) && !S.Sweep.OutputDir.IsEmpty() && !S.Sweep.Report.Steps.IsEmpty()) {
      DrainPendingScreenshotWrites();
      for (FS08WeatherSweepRecord& R : S.Sweep.Report.Steps) {
        if (!R.Screenshot.IsEmpty()) {
          R.bScreenshotSaved = FPaths::FileExists(FPaths::Combine(S.Sweep.OutputDir, R.Screenshot));
        }
      }
      if (S.Sweep.bRunning) S.Sweep.Report.FinishedAtS = Elapsed;
      const FString JsonPath = FPaths::Combine(S.Sweep.OutputDir, TEXT("weather-sweep-telemetry.json"));
      FFileHelper::SaveStringToFile(S08WeatherSwitcher::SerializeSweepTelemetryJson(S.Sweep.Report), *JsonPath,
                                    FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
    if (S.bBarAttached && S.OverlayRoot.IsValid() && GEngine && GEngine->GameViewport) {
      GEngine->GameViewport->RemoveViewportWidgetContent(S.OverlayRoot.ToSharedRef());
    }
    S.bBarAttached = false;
    S.OverlayRoot.Reset();
    S.BarWidget.Reset();
    WeatherSwitcher.Reset();
  }
  if (S08WeatherSwitcherUi::GActiveWeatherGameMode.Get() == this) {
    S08WeatherSwitcherUi::GActiveWeatherGameMode.Reset();
  }
}

void AS08FlowGameMode::SetWeatherSwitcherVisible(bool bVisible) {
  if (!WeatherSwitcher.IsValid()) return;
  FS08WeatherSwitcherSession& S = *WeatherSwitcher;
  S.bBarVisible = bVisible;

  if (bVisible && !S.bBarAttached && GEngine && GEngine->GameViewport) {
    TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);
    FS08WeatherSwitcherBarCallbacks Cb;
    Cb.OnCyclePreset = [WeakSelf](int32 Delta) {
      if (AS08FlowGameMode* Self = WeakSelf.Get()) {
        FString Reply;
        Self->ExecuteWeatherConsoleCommand({Delta >= 0 ? TEXT("next") : TEXT("prev")}, Reply);
      }
    };
    Cb.OnSelectPreset = [WeakSelf](const FString& PresetId) {
      if (AS08FlowGameMode* Self = WeakSelf.Get()) {
        FString Reply;
        Self->ExecuteWeatherConsoleCommand({PresetId}, Reply);
      }
    };
    Cb.OnToggleReducedMotion = [WeakSelf]() {
      if (AS08FlowGameMode* Self = WeakSelf.Get()) {
        const bool bCur = Self->BoardActor ? Self->BoardActor->GetWeatherTelemetry().bReducedMotion : false;
        FString Reply;
        Self->ExecuteWeatherConsoleCommand({bCur ? TEXT("rm=0") : TEXT("rm=1")}, Reply);
      }
    };
    Cb.OnToggleFinalStand = [WeakSelf]() {
      if (AS08FlowGameMode* Self = WeakSelf.Get()) {
        const bool bCur = Self->BoardActor ? Self->BoardActor->GetWeatherTelemetry().bFinalStand : false;
        FString Reply;
        Self->ExecuteWeatherConsoleCommand({bCur ? TEXT("final=0") : TEXT("final=1")}, Reply);
      }
    };
    Cb.OnForceThunder = [WeakSelf]() {
      if (AS08FlowGameMode* Self = WeakSelf.Get()) {
        FString Reply;
        Self->ExecuteWeatherConsoleCommand({TEXT("thunder")}, Reply);
      }
    };
    Cb.OnForceSpot = [WeakSelf]() {
      if (AS08FlowGameMode* Self = WeakSelf.Get()) {
        FString Reply;
        Self->ExecuteWeatherConsoleCommand({TEXT("spot")}, Reply);
      }
    };
    Cb.OnToggleSweep = [WeakSelf]() {
      if (AS08FlowGameMode* Self = WeakSelf.Get()) {
        FString Reply;
        Self->ExecuteWeatherConsoleCommand({TEXT("sweep")}, Reply);
      }
    };
    Cb.OnClose = [WeakSelf]() {
      if (AS08FlowGameMode* Self = WeakSelf.Get()) {
        Self->SetWeatherSwitcherVisible(false);
      }
    };

    FVector2D ViewportPx(1920.0, 1080.0);
    if (GEngine && GEngine->GameViewport) {
      FVector2D CurPx(0.0, 0.0);
      GEngine->GameViewport->GetViewportSize(CurPx);
      if (CurPx.X > 320.0 && CurPx.Y > 240.0) ViewportPx = CurPx;
    }
    const FS08WeatherBarDockRect Dock =
        S08WeatherSwitcher::ComputeBarDockRect(static_cast<float>(ViewportPx.X), static_cast<float>(ViewportPx.Y));
    S.BarWidget = SNew(SS08WeatherSwitcherBar, MoveTemp(Cb), Dock);
    S.OverlayRoot = SNew(SOverlay) +
                    SOverlay::Slot()
                        .HAlign(HAlign_Left)
                        .VAlign(VAlign_Top)
                        .Padding(FMargin(Dock.Left, Dock.Top, 0.0f, 0.0f))[S.BarWidget.ToSharedRef()];
    GEngine->GameViewport->AddViewportWidgetContent(S.OverlayRoot.ToSharedRef(), 2050);
    S.bBarAttached = true;
  }

  if (S.OverlayRoot.IsValid()) {
    S.OverlayRoot->SetVisibility(bVisible ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
  }
  if (S.BarWidget.IsValid()) {
    S.BarWidget->SetVisibility(bVisible ? EVisibility::Visible : EVisibility::Collapsed);
  }
  S.UiRefreshAccum = 1.0f;
}

bool AS08FlowGameMode::IsWeatherSweepActive() const {
  return WeatherSwitcher.IsValid() && WeatherSwitcher->Sweep.bRunning;
}

bool AS08FlowGameMode::IsCursorOverWeatherSwitcher(float ViewportX, float ViewportY) const {
  if (!WeatherSwitcher.IsValid() || !WeatherSwitcher->bBarVisible || !WeatherSwitcher->BarWidget.IsValid()) {
    return false;
  }
  return WeatherSwitcher->BarWidget->ContainsViewportPoint(ViewportX, ViewportY);
}

void AS08FlowGameMode::NotifyWeatherThunderSubtitleEmitted() {
  if (WeatherSwitcher.IsValid() && WeatherSwitcher->Sweep.bRunning) {
    WeatherSwitcher->Sweep.bStepThunderSubtitle = true;
  }
}

void AS08FlowGameMode::StartWeatherSweep(const FString& DirOverride) {
  if (!WeatherSwitcher.IsValid() || !BoardActor || !BoardActor->IsMapImageActive() ||
      !BoardActor->GetWeatherRuntime().Controller.IsConfigured()) {
    return;
  }
  FS08WeatherSwitcherSession& S = *WeatherSwitcher;
  FS08WeatherPlaytestSweep& W = S.Sweep;
  const FString SavedDir = !DirOverride.IsEmpty() ? DirOverride : W.OutputDir;
  const float SavedStepS = W.StepSeconds;
  const bool SavedExit = W.bExitOnDone;

  W.ResetRunState();
  W.StepSeconds = SavedStepS > 0.4f ? SavedStepS : S08WeatherSwitcher::DefaultSweepStepSeconds;
  W.bExitOnDone = SavedExit;

  const FS08WeatherRuntime& Wrt = BoardActor->GetWeatherRuntime();
  const FString MapSlug = Wrt.Controller.GetMapSlug();
  if (!SavedDir.IsEmpty()) {
    W.OutputDir = SavedDir;
  } else {
    const FString Stamp = FDateTime::Now().ToString(TEXT("%Y%m%d-%H%M%S"));
    W.OutputDir = FPaths::ConvertRelativePathToFull(
        FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("WeatherSweeps"), MapSlug + TEXT("-") + Stamp));
  }
  IFileManager::Get().MakeDirectory(*W.OutputDir, /*Tree=*/true);

  W.Steps = S08WeatherSwitcher::BuildSweepSteps(Wrt.Profiles, MapSlug);
  W.Report.MapSlug = MapSlug;
  W.Report.Enclosure = S08WeatherEnclosureName(Wrt.Controller.GetEnclosure());
  W.Report.GameId = Flow.IsValid() ? Flow->GetRoom().GameId : FString();
  W.Report.StepSeconds = W.StepSeconds;
  W.Report.TotalSteps = W.Steps.Num();
  W.Report.StartedAtS = Elapsed;
  W.Report.AllowedPresets = Wrt.GetAllowedPresetsForActiveMap();

  W.bRunning = !W.Steps.IsEmpty();
  W.CurrentIndex = -1;
  S.LastActionNote = FString::Printf(TEXT("Sweep started (%d steps)"), W.Steps.Num());

  FS08Trace::Write(FString::Printf(TEXT("WEATHER-SWEEP start map=%s enclosure=%s steps=%d stepS=%.2f dir=%s"), *MapSlug,
                                   *W.Report.Enclosure, W.Steps.Num(), W.StepSeconds, *W.OutputDir));
}

void AS08FlowGameMode::StopWeatherSweep(const TCHAR* Reason) {
  if (!WeatherSwitcher.IsValid()) return;
  FS08WeatherSwitcherSession& S = *WeatherSwitcher;
  FS08WeatherPlaytestSweep& W = S.Sweep;
  if (!W.bRunning) return;
  W.bRunning = false;
  W.Report.FinishedAtS = Elapsed;
  if (!W.OutputDir.IsEmpty()) {
    DrainPendingScreenshotWrites();
    for (FS08WeatherSweepRecord& R : W.Report.Steps) {
      if (!R.Screenshot.IsEmpty()) {
        R.bScreenshotSaved = FPaths::FileExists(FPaths::Combine(W.OutputDir, R.Screenshot));
      }
    }
    const FString JsonPath = FPaths::Combine(W.OutputDir, TEXT("weather-sweep-telemetry.json"));
    FFileHelper::SaveStringToFile(S08WeatherSwitcher::SerializeSweepTelemetryJson(W.Report), *JsonPath,
                                  FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    FS08Trace::Write(FString::Printf(TEXT("WEATHER-SWEEP stopped reason=%s map=%s completed=%d/%d json=%s"),
                                     Reason ? Reason : TEXT("manual"), *W.Report.MapSlug, W.Report.Steps.Num(),
                                     W.Report.TotalSteps, *JsonPath));
  }
  S.LastActionNote = FString::Printf(TEXT("Sweep stopped (%s)"), Reason ? Reason : TEXT("manual"));
}

void AS08FlowGameMode::ExecuteWeatherConsoleCommand(const TArray<FString>& Args, FString& OutReply) {
  if (!WeatherSwitcher.IsValid()) {
    OutReply = TEXT("weather switcher unavailable");
    return;
  }
  FS08WeatherSwitcherSession& S = *WeatherSwitcher;

  auto FormatStatus = [this, &S]() {
    if (!BoardActor || !BoardActor->IsMapImageActive()) return FString(TEXT("status: no active map board"));
    const FS08WeatherLiveStats St = BoardActor->GetWeatherTelemetry();
    int32 PlayingBeds = 0;
    if (AudioDirector) {
      for (const TObjectPtr<UAudioComponent>& Bed : AudioDirector->WeatherBeds) {
        if (Bed && Bed->IsPlaying()) ++PlayingBeds;
      }
    }
    return FString::Printf(
        TEXT("map=%s enc=%s preset=%s src=%s int=%.2f blend=%.2f emitters=%d live=%d canopy=%d flash=%.3f ")
        TEXT("flicker=%.2f lpf=%d:%.0f beds=%d rm=%d final=%d thunder=%d spot=%d bar=%d sweep=%d"),
        *St.MapSlug, S08WeatherEnclosureName(St.Enclosure), *St.PresetId, *St.Source, St.EffectiveIntensity,
        St.BlendAlpha, St.EmitterCount, St.LiveParticleCount, St.CanopyEmitterCount, St.WeatherFlash,
        St.LanternFlickerMul, St.bLpfEnabled ? 1 : 0, St.LpfCutoffHz, PlayingBeds, St.bReducedMotion ? 1 : 0,
        St.bFinalStand ? 1 : 0, St.ThunderTriggerCount, St.SpotTriggerCount, S.bBarVisible ? 1 : 0,
        S.Sweep.bRunning ? 1 : 0);
  };

  if (Args.IsEmpty()) {
    OutReply = FormatStatus();
    return;
  }

  TArray<FString> Replies;
  for (const FString& RawArg : Args) {
    const FString Tok = RawArg.TrimStartAndEnd().ToLower();
    if (Tok.IsEmpty()) continue;

    if (Tok == TEXT("status")) {
      Replies.Add(FormatStatus());
    } else if (Tok == TEXT("bar=1") || Tok == TEXT("bar=on") || Tok == TEXT("bar=true")) {
      SetWeatherSwitcherVisible(true);
      Replies.Add(TEXT("bar=1"));
    } else if (Tok == TEXT("bar=0") || Tok == TEXT("bar=off") || Tok == TEXT("bar=false")) {
      SetWeatherSwitcherVisible(false);
      Replies.Add(TEXT("bar=0"));
    } else if (Tok == TEXT("bar=toggle") || Tok == TEXT("bar")) {
      SetWeatherSwitcherVisible(!S.bBarVisible);
      Replies.Add(FString::Printf(TEXT("bar=%d"), S.bBarVisible ? 1 : 0));
    } else if (Tok == TEXT("sweep")) {
      if (S.Sweep.bRunning) {
        StopWeatherSweep(TEXT("toggle"));
        Replies.Add(TEXT("sweep=stopped"));
      } else if (BoardActor && BoardActor->IsMapImageActive() &&
                 BoardActor->GetWeatherRuntime().Controller.IsConfigured()) {
        StartWeatherSweep(FString());
        Replies.Add(FString::Printf(TEXT("sweep=started(%d)"), S.Sweep.Steps.Num()));
      } else {
        Replies.Add(TEXT("sweep=no-board"));
      }
    } else if (!BoardActor || !BoardActor->IsMapImageActive()) {
      Replies.Add(TEXT("no-active-board"));
    } else if (Tok == TEXT("next")) {
      const bool bOk = BoardActor->CycleWeatherPreset(+1, 1.2f);
      Replies.Add(bOk ? TEXT("preset=") + BoardActor->GetWeatherTelemetry().PresetId : TEXT("next-failed"));
    } else if (Tok == TEXT("prev")) {
      const bool bOk = BoardActor->CycleWeatherPreset(-1, 1.2f);
      Replies.Add(bOk ? TEXT("preset=") + BoardActor->GetWeatherTelemetry().PresetId : TEXT("prev-failed"));
    } else if (Tok == TEXT("thunder")) {
      const bool bOk = BoardActor->ForceWeatherThunder();
      Replies.Add(bOk ? TEXT("thunder=triggered") : TEXT("thunder=blocked"));
    } else if (Tok == TEXT("spot")) {
      const bool bOk = BoardActor->ForceWeatherSpot();
      Replies.Add(bOk ? TEXT("spot=triggered") : TEXT("spot=blocked"));
    } else if (Tok.StartsWith(TEXT("rm="))) {
      const FString Val = Tok.Mid(3);
      const int32 Rm = (Val == TEXT("1") || Val == TEXT("true") || Val == TEXT("on")) ? 1 : 0;
      const bool bOk = BoardActor->SetSwitcherWeather(FString(), 0.5f, -1.0f, Rm, -1, false);
      Replies.Add(bOk ? FString::Printf(TEXT("rm=%d"), Rm) : TEXT("rm-failed"));
    } else if (Tok.StartsWith(TEXT("final="))) {
      const FString Val = Tok.Mid(6);
      const int32 Fin = (Val == TEXT("1") || Val == TEXT("true") || Val == TEXT("on")) ? 1 : 0;
      const bool bOk = BoardActor->SetSwitcherWeather(FString(), 0.5f, -1.0f, -1, Fin, false, 1.0f);
      Replies.Add(bOk ? FString::Printf(TEXT("final=%d"), Fin) : TEXT("final-failed"));
    } else if (Tok == TEXT("clear") || Tok == TEXT("off") || Tok == TEXT("auto") || Tok == TEXT("default") ||
               BoardActor->GetWeatherRuntime().Profiles.FindPreset(Tok) != nullptr) {
      const bool bOk = BoardActor->SetSwitcherWeather(Tok, 1.2f);
      Replies.Add(bOk ? TEXT("weather=") + Tok : TEXT("weather-failed=") + Tok);
    } else {
      Replies.Add(TEXT("unknown=") + Tok);
    }
  }

  OutReply = FString::Join(Replies, TEXT(" "));
  S.LastActionNote = OutReply;
  S.UiRefreshAccum = 1.0f;
}

void AS08FlowGameMode::TickWeatherSwitcher(float DeltaSeconds) {
  if (!WeatherSwitcher.IsValid()) return;
  FS08WeatherSwitcherSession& S = *WeatherSwitcher;

  // Smoothed FPS readout.
  const float InstDt = FMath::Max(0.001f, static_cast<float>(FApp::GetDeltaTime()));
  const float InstFps = FMath::Clamp(1.0f / InstDt, 1.0f, 500.0f);
  S.SmoothedFps = FMath::Lerp(S.SmoothedFps, InstFps, 0.12f);

  // Hotkey F8 toggles the in-game Weather Switcher bar cleanly during gameplay / bench / art view.
  if (APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr) {
    if (PC->WasInputKeyJustPressed(EKeys::F8)) {
      SetWeatherSwitcherVisible(!S.bBarVisible);
      FS08Trace::Write(FString::Printf(TEXT("WEATHER-SWITCHER hotkey=F8 bar=%d"), S.bBarVisible ? 1 : 0));
    }
  }

  const bool bLiveMatchReady =
      BoardActor && BoardActor->IsMapImageActive() && BoardActor->GetWeatherRuntime().Controller.IsConfigured() &&
      (bBench || (Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && MatchState.AppliedCount > 0));

  // Auto-arm CLI sweep (-S08WeatherSweepDir=) once the real live match board is active (never on the menu backdrop!).
  FS08WeatherPlaytestSweep& W = S.Sweep;
  if (W.bArmedFromCli && !W.bRunning && !W.bCompleted && bLiveMatchReady && !Hud.bGameOver) {
    if (W.ReadyAtElapsed < 0.0f) {
      W.ReadyAtElapsed = Elapsed + 0.8f;
    } else if (Elapsed >= W.ReadyAtElapsed) {
      StartWeatherSweep(W.OutputDir);
    }
  }

  // Stop & flush cleanly if the live match ended mid-sweep.
  if (W.bRunning && (Hud.bGameOver || !bLiveMatchReady)) {
    StopWeatherSweep(Hud.bGameOver ? TEXT("game-over") : TEXT("board-left"));
  }

  // Drive active live-game full-parameter weather sweep step machine.
  if (W.bRunning && bLiveMatchReady) {
    auto EnterStep = [&](int32 Idx) {
      W.CurrentIndex = Idx;
      W.StepElapsed = 0.0f;
      W.bStepActionTriggered = false;
      W.TicksSinceTrigger = 0;
      W.bStepShotRequested = false;
      W.StepShotRequestedAt = -1.0f;
      W.StepShotFile.Reset();
      W.StepShotAbsPath.Reset();
      W.StepPeakFlash = 0.0f;
      W.bStepThunderSubtitle = false;
      W.StepFrameMsSum = 0.0;
      W.StepFrameCount = 0;
      W.TelemetryRefreshAccum = 0.0f;

      const FS08WeatherLiveStats Pre = BoardActor->GetWeatherTelemetry();
      W.CachedLiveStats = Pre;
      W.StepStartThunderCount = Pre.ThunderTriggerCount;
      W.StepStartSpotCount = Pre.SpotTriggerCount;

      const FS08WeatherSweepStep& Step = W.Steps[Idx];
      const float BlendS = FMath::Clamp(W.StepSeconds * 0.38f, 0.25f, 1.2f);
      switch (Step.Action) {
        case ES08WeatherSweepAction::DefaultResolved:
          // Observe initial match-resolved weather without overriding it.
          break;
        case ES08WeatherSweepAction::Preset:
          BoardActor->SetSwitcherWeather(Step.PresetId, BlendS, 1.0f, /*RM=*/0, /*Final=*/0, /*bInstant=*/false,
                                         BlendS);
          break;
        case ES08WeatherSweepAction::FinalStand:
          BoardActor->SetSwitcherWeather(Step.PresetId, BlendS, 1.0f, /*RM=*/0, /*Final=*/1, /*bInstant=*/false,
                                         FMath::Min(0.9f, BlendS));
          break;
        case ES08WeatherSweepAction::ForceThunder:
          BoardActor->SetSwitcherWeather(Step.PresetId, FMath::Min(0.6f, BlendS), 1.0f, /*RM=*/0, /*Final=*/0,
                                         /*bInstant=*/false, BlendS);
          break;
        case ES08WeatherSweepAction::ForceSpot:
          BoardActor->SetSwitcherWeather(Step.PresetId, FMath::Min(0.6f, BlendS), 1.0f, /*RM=*/0, /*Final=*/0,
                                         /*bInstant=*/false, BlendS);
          break;
        case ES08WeatherSweepAction::ReducedMotion:
          BoardActor->SetSwitcherWeather(Step.PresetId, FMath::Min(0.7f, BlendS), 1.0f, /*RM=*/1, /*Final=*/0,
                                         /*bInstant=*/false, BlendS);
          break;
        case ES08WeatherSweepAction::ModeOff:
          BoardActor->SetSwitcherWeather(TEXT("off"), FMath::Min(0.95f, BlendS), 0.0f, /*RM=*/0, /*Final=*/0,
                                         /*bInstant=*/false, BlendS);
          break;
        case ES08WeatherSweepAction::RestoreAuto:
          BoardActor->SetSwitcherWeather(TEXT("auto"), BlendS, -1.0f, /*RM=*/-1, /*Final=*/0, /*bInstant=*/false,
                                         BlendS);
          break;
      }
      S.LastActionNote = FString::Printf(TEXT("Sweep %d/%d: %s"), Idx + 1, W.Steps.Num(), *Step.Label);
    };

    if (W.CurrentIndex < 0) {
      EnterStep(0);
    } else if (W.Steps.IsValidIndex(W.CurrentIndex)) {
      const FS08WeatherSweepStep& Step = W.Steps[W.CurrentIndex];
      const float SafeDt = FMath::Max(0.0f, DeltaSeconds);
      W.StepElapsed += SafeDt;
      // BUG-LIVE-09: read cheap WeatherFlash/Thunder counters O(1) on tick; throttle particle counting to 10 Hz.
      const FS08WeatherRuntime& Wrt = BoardActor->GetWeatherRuntime();
      W.StepPeakFlash = FMath::Max(W.StepPeakFlash, Wrt.LastState.WeatherFlash);
      W.StepFrameMsSum += static_cast<double>(FApp::GetDeltaTime() * 1000.0);
      ++W.StepFrameCount;
      W.TelemetryRefreshAccum += SafeDt;
      if (W.TelemetryRefreshAccum >= 0.10f) {
        W.TelemetryRefreshAccum = 0.0f;
        W.CachedLiveStats = BoardActor->GetWeatherTelemetry();
      }

      // One-shot trigger timing inside ForceThunder / ForceSpot / ReducedMotion steps.
      const float TriggerAtS = FMath::Clamp(W.StepSeconds * 0.28f, 0.35f, 0.90f);
      if (!W.bStepActionTriggered && W.StepElapsed >= TriggerAtS) {
        if (Step.bTriggerThunder) {
          W.bStepActionTriggered = true;
          W.TicksSinceTrigger = 0;
          BoardActor->ForceWeatherThunder();
        } else if (Step.bTriggerSpot) {
          W.bStepActionTriggered = true;
          W.TicksSinceTrigger = 0;
          BoardActor->ForceWeatherSpot();
        }
      } else if (W.bStepActionTriggered) {
        ++W.TicksSinceTrigger;
      }

      // Request 1920x1080 screenshot per step:
      // - For ForceThunder: capture on the tick right after the forced strike so flash & arc are visible.
      // - For all other steps: capture ~0.35s before step end once smooth blend / fade-out has settled.
      const bool bWantShotNow =
          !W.bStepShotRequested &&
          ((Step.Action == ES08WeatherSweepAction::ForceThunder && W.bStepActionTriggered && W.TicksSinceTrigger >= 1) ||
           (Step.Action != ES08WeatherSweepAction::ForceThunder &&
            W.StepElapsed >= FMath::Max(0.25f, W.StepSeconds - 0.35f)));
      if (bWantShotNow && !W.OutputDir.IsEmpty() && !IsEvidenceCaptureBusy()) {
        // Refresh the visible bar readout immediately BEFORE requesting the screenshot so Th/Int/Step match the frame.
        if (S.bBarVisible && S.BarWidget.IsValid()) {
          W.CachedLiveStats = BoardActor->GetWeatherTelemetry();
          W.TelemetryRefreshAccum = 0.0f;
          FS08WeatherSwitcherBarSnapshot PreShotSnap;
          PreShotSnap.Stats = W.CachedLiveStats;
          if (AudioDirector) {
            for (const TObjectPtr<UAudioComponent>& Bed : AudioDirector->WeatherBeds) {
              if (Bed && Bed->IsPlaying()) ++PreShotSnap.WeatherBedsPlaying;
            }
          }
          PreShotSnap.Fps = S.SmoothedFps;
          PreShotSnap.bSweepRunning = W.bRunning;
          PreShotSnap.SweepStepIndex = FMath::Max(0, W.CurrentIndex);
          PreShotSnap.SweepTotalSteps = W.Steps.Num();
          PreShotSnap.SweepStepLabel = Step.Label;
          PreShotSnap.LastActionNote = S.LastActionNote;
          S.BarWidget->UpdateSnapshot(PreShotSnap);
          S.UiRefreshAccum = 0.0f;
        }
        W.bStepShotRequested = true;
        W.StepShotRequestedAt = Elapsed;
        W.StepShotFile = FString::Printf(TEXT("sweep-%02d-%s.png"), Step.Index, *Step.Label);
        W.StepShotAbsPath = FPaths::Combine(W.OutputDir, W.StepShotFile);
        const bool bPrevShotTaken = bShotTaken;
        TakeEvidenceShot(W.StepShotAbsPath);
        bShotTaken = bPrevShotTaken;
      }

      // Finalize step after StepSeconds (for ForceThunder, wait long enough for delayed thunder + subtitle to fire;
      // wait only for GameThread pixel handoff to ThreadPool, NOT disk PNG encode, so steps advance without stalls).
      float RequiredStepS = W.StepSeconds;
      if (Step.Action == ES08WeatherSweepAction::ForceThunder && W.bStepActionTriggered &&
          Wrt.ThunderTriggerCount > W.StepStartThunderCount && Wrt.LastThunderDelayMs > 0) {
        RequiredStepS =
            FMath::Max(RequiredStepS, TriggerAtS + static_cast<float>(Wrt.LastThunderDelayMs) * 0.001f + 0.25f);
      }
      const bool bShotDone = !W.bStepShotRequested ||
                             (!IsEvidenceCaptureBusy() && EvidenceShotQueue.Num() == 0) ||
                             (W.StepShotRequestedAt >= 0.0f && Elapsed >= W.StepShotRequestedAt + 1.0f);
      if (W.StepElapsed >= RequiredStepS && bShotDone) {
        const FS08WeatherLiveStats EndStats = BoardActor->GetWeatherTelemetry();
        W.StepPeakFlash = FMath::Max(W.StepPeakFlash, EndStats.WeatherFlash);

        int32 PlayingBeds = 0;
        TArray<FString> BedIds;
        if (AudioDirector) {
          for (const TObjectPtr<UAudioComponent>& Bed : AudioDirector->WeatherBeds) {
            if (Bed && Bed->IsPlaying()) ++PlayingBeds;
          }
          BedIds = AudioDirector->ActiveWeatherBedIds;
        }

        FS08WeatherSweepRecord Rec;
        Rec.Index = Step.Index;
        Rec.Label = Step.Label;
        Rec.Action = S08WeatherSweepActionName(Step.Action);
        Rec.Preset = EndStats.PresetId;
        Rec.Source = EndStats.Source;
        Rec.Enclosure = S08WeatherEnclosureName(EndStats.Enclosure);
        Rec.Intensity = EndStats.EffectiveIntensity;
        Rec.BlendAlpha = EndStats.BlendAlpha;
        Rec.Emitters = EndStats.EmitterCount;
        Rec.LiveParticles = EndStats.LiveParticleCount;
        Rec.CanopyEmitters = EndStats.CanopyEmitterCount;
        Rec.PeakFlash = W.StepPeakFlash;
        Rec.EndFlash = EndStats.WeatherFlash;
        Rec.Flash = Step.bTriggerThunder ? W.StepPeakFlash : EndStats.WeatherFlash;
        Rec.LanternFlickerMul = EndStats.LanternFlickerMul;
        Rec.bLpfEnabled = EndStats.bLpfEnabled;
        Rec.LpfHz = EndStats.LpfCutoffHz;
        Rec.WeatherBedsPlaying = PlayingBeds;
        Rec.WeatherBedIds = MoveTemp(BedIds);
        Rec.bReducedMotion = EndStats.bReducedMotion;
        Rec.bFinalStand = EndStats.bFinalStand;
        Rec.bThunderTriggered = EndStats.ThunderTriggerCount > W.StepStartThunderCount;
        Rec.ThunderBank = Rec.bThunderTriggered ? EndStats.LastThunderBank : FString();
        Rec.ThunderDelayMs = Rec.bThunderTriggered ? EndStats.LastThunderDelayMs : 0;
        Rec.bThunderSubtitleEmitted = W.bStepThunderSubtitle;
        Rec.bSpotTriggered = EndStats.SpotTriggerCount > W.StepStartSpotCount;
        Rec.SpotBank = Rec.bSpotTriggered ? EndStats.LastSpotBank : FString();
        Rec.FrameMs = W.StepFrameCount > 0 ? static_cast<float>(W.StepFrameMsSum / W.StepFrameCount) : 16.67f;
        Rec.Fps = Rec.FrameMs > 0.01f ? (1000.0f / Rec.FrameMs) : S.SmoothedFps;
        Rec.MatchStage = S08WeatherSwitcherUi::StageName(Flow.IsValid() ? Flow->GetStage() : ES08Stage::Boot, bBench);
        Rec.TurnNumber = Hud.bValid ? Hud.TurnCount : 0;
        Rec.bInCombat = CommandUi.Combat.bPresent || (MatchPresentation && MatchPresentation->CombatStage.IsActive());
        Rec.Screenshot = W.StepShotFile;
        Rec.bScreenshotSaved = !W.StepShotAbsPath.IsEmpty() && FPaths::FileExists(W.StepShotAbsPath);

        FS08Trace::Write(S08WeatherSwitcher::FormatSweepStepTraceLine(Rec, W.Steps.Num()));
        W.Report.Steps.Add(MoveTemp(Rec));

        const int32 NextIdx = W.CurrentIndex + 1;
        const bool bDone = NextIdx >= W.Steps.Num();
        if (bDone) {
          // BUG-LIVE-09: drain ALL async PNG workers BEFORE serializing final telemetry JSON so every step's
          // bScreenshotSaved reflects the real on-disk PNG state (never stale false from mid-flight ThreadPool encodes).
          DrainPendingScreenshotWrites();
          W.bRunning = false;
          W.bCompleted = true;
          W.Report.bCompleted = true;
          W.Report.FinishedAtS = Elapsed;
          S.LastActionNote = FString::Printf(TEXT("Sweep done (%d/%d)"), W.Report.Steps.Num(), W.Steps.Num());
        }

        if (!W.OutputDir.IsEmpty()) {
          for (FS08WeatherSweepRecord& R : W.Report.Steps) {
            if (!R.Screenshot.IsEmpty()) {
              R.bScreenshotSaved = FPaths::FileExists(FPaths::Combine(W.OutputDir, R.Screenshot));
            }
          }
          const FString JsonPath = FPaths::Combine(W.OutputDir, TEXT("weather-sweep-telemetry.json"));
          FFileHelper::SaveStringToFile(S08WeatherSwitcher::SerializeSweepTelemetryJson(W.Report), *JsonPath,
                                        FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
          if (bDone) {
            FS08Trace::Write(FString::Printf(TEXT("WEATHER-SWEEP done map=%s completed=%d/%d json=%s"),
                                             *W.Report.MapSlug, W.Report.Steps.Num(), W.Report.TotalSteps, *JsonPath));
          }
        }

        if (bDone) {
          if (W.bExitOnDone) {
            // BUG-LIVE-09 & BUG-LIVE-10: ensure any remaining async screenshot lines & AUDIO-REC stop
            // flush BEFORE closing FS08Trace so final restore_auto.png and audioRec.stopped=true are 100% preserved.
            DrainPendingScreenshotWrites();
            if (AudioDirector) {
              AudioDirector->StopAudioRecording(TEXT("sweep-exit"), NowMs());
            }
            FS08Trace::Close();
            FGenericPlatformMisc::RequestExit(false);
            return;
          }
        } else {
          EnterStep(NextIdx);
        }
      }
    }
  }

  // Refresh visible Slate bar readout at ~10 Hz (zero per-frame allocation churn).
  if (S.bBarVisible && S.BarWidget.IsValid()) {
    S.UiRefreshAccum += FMath::Max(0.0f, DeltaSeconds);
    if (S.UiRefreshAccum >= 0.10f) {
      S.UiRefreshAccum = 0.0f;
      FS08WeatherSwitcherBarSnapshot Snap;
      if (BoardActor && BoardActor->IsMapImageActive()) {
        Snap.Stats = (W.bRunning && W.CachedLiveStats.bConfigured) ? W.CachedLiveStats
                                                                   : BoardActor->GetWeatherTelemetry();
      }
      if (AudioDirector) {
        for (const TObjectPtr<UAudioComponent>& Bed : AudioDirector->WeatherBeds) {
          if (Bed && Bed->IsPlaying()) ++Snap.WeatherBedsPlaying;
        }
      }
      Snap.Fps = S.SmoothedFps;
      Snap.bSweepRunning = W.bRunning;
      Snap.SweepStepIndex = FMath::Max(0, W.CurrentIndex);
      Snap.SweepTotalSteps = W.Steps.Num();
      Snap.SweepStepLabel = W.Steps.IsValidIndex(W.CurrentIndex) ? W.Steps[W.CurrentIndex].Label : FString();
      Snap.LastActionNote = S.LastActionNote;
      S.BarWidget->UpdateSnapshot(Snap);
    }
  }
}

#endif  // !UE_BUILD_SHIPPING
