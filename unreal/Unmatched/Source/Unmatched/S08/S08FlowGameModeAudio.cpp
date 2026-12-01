// AU-S4 (docs/game-design/audio/02-audio-design.md, 05-production-plan AUC-U01..U05): the UE adapter of the music,
// the hero lines with subtitles, the map ambience and the extra CUE sounds. The decisions are world-free
// (FS08MusicDirector, FS08VoDirector, FS08AmbienceScheduler, FS08CueSound); this file loads the sounds, owns the audio
// components and calls the directors from the presentation events of the game mode:
//   - match start (first applied board): STG-MATCH-START, the map theme, the ambience, the match-start lines;
//   - CUE-008 attack / CUE-009 defense: combat music, the attack / defend lines, their sounds;
//   - the combat staging: card flips (or the no-defense stamp), effect-line bells, the slam, the lunge whoosh, the
//     block at damage 0, signature-card lines at the slam (public from the reveal on);
//   - hits (CUE-011, one "multi" sound per frame), heals (CUE-012), low HP (final stand), deaths (CUE-013), the
//     sidekick-down stings; schemes / boosts / discards of the card slot; the hand limit; the result (CUE-016).
// Music: both layers of a theme start in the same frame (sample-aligned), the director moves their gains. VO: one
// component, subtitles in a Slate line at the bottom centre (UI-ACC-015). Ambience: looping beds + scheduled spots,
// silent in -Bench (the env FX are frozen there).
// AU-S5 (07-production-log §9): Medusa's gaze head (request / beam / decline), Arthur's ability boost (and its fizzle
// when the attack card is cancelled), the push of an enemy figure, the move candidates, the placement cascade, the
// defense deadline beeps, the menu theme and the login sounds; -S08AudioRecord writes the client's output for the
// loudness pass.
#include "S08HeroesV2.h"

#include "AudioDeviceManager.h"
#include "AudioMixerDevice.h"
#include "Components/AudioComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Internationalization/Culture.h"
#include "Internationalization/Internationalization.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "S08BoardActor.h"
#include "S08FlowGameMode.h"
#include "S08TraceLog.h"
#include "Sound/SampleBufferIO.h"
#include "S08MixLimiter.h"
#include "AudioMixerBlueprintLibrary.h"
#include "Sound/SoundBase.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

DEFINE_LOG_CATEGORY_STATIC(LogS08Audio, Log, All);

namespace {
FString SpeakerName(const FString& Key, bool bRu) {
  if (Key == TEXT("ARTHUR")) return bRu ? TEXT("Король Артур")
                                        : TEXT("King Arthur");
  if (Key == TEXT("MERLIN")) return bRu ? TEXT("Мерлин") : TEXT("Merlin");
  if (Key == TEXT("MEDUSA")) return bRu ? TEXT("Медуза") : TEXT("Medusa");
  if (Key == TEXT("DRACULA")) return bRu ? TEXT("Дракула") : TEXT("Dracula");
  if (Key == TEXT("INVISIBLEMAN")) return bRu ? TEXT("Человек-невидимка") : TEXT("Invisible Man");
  if (Key == TEXT("ODANOBUNAGA")) return bRu ? TEXT("Ода Нобунага") : TEXT("Oda Nobunaga");
  if (Key == TEXT("TOMOEGOZEN")) return bRu ? TEXT("Томоэ Годзэн") : TEXT("Tomoe Gozen");
  if (Key == TEXT("HAMLET")) return bRu ? TEXT("Гамлет") : TEXT("Hamlet");
  if (Key == TEXT("ANNIECHRISTMAS")) return bRu ? TEXT("Энни Кристмас") : TEXT("Annie Christmas");
  if (Key == TEXT("DRJILLTRENT")) return bRu ? TEXT("Доктор Джилл Трент") : TEXT("Dr. Jill Trent");
  if (Key == TEXT("TITANIA")) return bRu ? TEXT("Титания") : TEXT("Titania");
  if (Key == TEXT("LOKI")) return bRu ? TEXT("Локи") : TEXT("Loki");
  if (Key == TEXT("CHUPACABRA")) return bRu ? TEXT("Чупакабра") : TEXT("Chupacabra");
  if (Key == TEXT("BLACKBEARD")) return bRu ? TEXT("Чёрная Борода") : TEXT("Blackbeard");
  if (Key == TEXT("PANDORA")) return bRu ? TEXT("Пандора") : TEXT("Pandora");
  if (Key == TEXT("NIKOLATESLA")) return bRu ? TEXT("Никола Тесла") : TEXT("Nikola Tesla");
  if (Key == TEXT("GOLDENBAT")) return bRu ? TEXT("Золотая Летучая Мышь") : TEXT("Golden Bat");
  if (Key == TEXT("HARRYHOUDINI")) return bRu ? TEXT("Гарри Гудини") : TEXT("Harry Houdini");
  if (Key == TEXT("THEGENIE")) return bRu ? TEXT("Джинн") : TEXT("The Genie");
  if (Key == TEXT("SUNWUKONG")) return bRu ? TEXT("Сунь Укун") : TEXT("Sun Wukong");
  if (Key == TEXT("DRJEKYLL")) return bRu ? TEXT("Доктор Джекил") : TEXT("Dr. Jekyll");
  if (Key == TEXT("MRHYDE")) return bRu ? TEXT("Мистер Хайд") : TEXT("Mr. Hyde");
  if (Key == TEXT("YENNENGA")) return bRu ? TEXT("Йенненга") : TEXT("Yennenga");
  if (Key == TEXT("BLOODYMARY")) return bRu ? TEXT("Кровавая Мэри") : TEXT("Bloody Mary");
  if (Key == TEXT("ACHILLES")) return bRu ? TEXT("Ахиллес") : TEXT("Achilles");
  if (Key == TEXT("BEOWULF")) return bRu ? TEXT("Беовульф") : TEXT("Beowulf");
  if (Key == TEXT("LITTLERED")) return bRu ? TEXT("Красная Шапочка") : TEXT("Little Red");
  if (Key == TEXT("ROBINHOOD")) return bRu ? TEXT("Робин Гуд") : TEXT("Robin Hood");
  if (Key == TEXT("BRUCELEE")) return bRu ? TEXT("Брюс Ли") : TEXT("Bruce Lee");
  if (Key == TEXT("MUHAMMADALI")) return bRu ? TEXT("Мухаммед Али") : TEXT("Muhammad Ali");
  if (Key == TEXT("SHERLOCKHOLMES")) return bRu ? TEXT("Шерлок Холмс") : TEXT("Sherlock Holmes");
  if (Key == TEXT("SINBAD")) return bRu ? TEXT("Синдбад") : TEXT("Sinbad");
  if (Key == TEXT("ALICE")) return bRu ? TEXT("Алиса") : TEXT("Alice");
  if (Key == TEXT("BIGFOOT")) return bRu ? TEXT("Бигфут") : TEXT("Bigfoot");
  if (Key == TEXT("ANCIENTLESHEN")) return bRu ? TEXT("Древний Леший") : TEXT("Ancient Leshen");
  if (Key == TEXT("ANGEL")) return bRu ? TEXT("Энджел") : TEXT("Angel");
  if (Key == TEXT("WILLIAMSHAKESPEARE")) return bRu ? TEXT("Уильям Шекспир") : TEXT("William Shakespeare");
  if (S08AudioBank::IsWaywardSister(Key)) {
    const TCHAR Number = Key == TEXT("WAYWARDSISTER") ? TEXT('1') : Key[Key.Len() - 1];
    return FString::Printf(TEXT("%s %c"), bRu ? TEXT("Вещая сестра") : TEXT("Wayward Sister"), Number);
  }
  return Key;
}

/** Signature cards (02 §3.3, §4.7): the speaker, its line event and the effect sound. */
struct FSignatureCard {
  const TCHAR* Name;
  const TCHAR* Speaker;
  const TCHAR* Event;
  const TCHAR* Fx;
  bool bRequireSpeaker = false;
  const TCHAR* AlternateFighter = nullptr;
  bool bPrefixMatch = false;
};
const FSignatureCard* FindSignature(const FString& CardName, const FString& FighterKey) {
  static const FSignatureCard Cards[] = {
      {TEXT("Excalibur"), TEXT("ARTHUR"), TEXT("CARD-EXCALIBUR"), TEXT("CMB-HIT-HEAVY")},
      {TEXT("The Holy Grail"), TEXT("ARTHUR"), TEXT("CARD-GRAIL"), TEXT("CMB-HEAL-GRAIL")},
      {TEXT("The Lady of the Lake"), TEXT("ARTHUR"), TEXT("CARD-LADY"), TEXT("FX-LADY-LAKE")},
      {TEXT("Prophecy"), TEXT("MERLIN"), TEXT("CARD-PROPHECY"), TEXT("FX-PROPHECY")},
      {TEXT("Command the Storms"), TEXT("MERLIN"), TEXT("CARD-STORMS"), TEXT("FX-STORM")},
      {TEXT("Restless Spirits"), TEXT("MERLIN"), TEXT("CARD-SPIRITS"), TEXT("FX-SPIRITS")},
      {TEXT("Bewilderment"), TEXT("MERLIN"), TEXT("CARD-BEWILDERMENT"), TEXT("CMB-BLOCK-ILLUSION")},
      {TEXT("Gaze of Stone"), TEXT("MEDUSA"), TEXT("CARD-GAZE-OF-STONE"), TEXT("FX-PETRIFY")},
      {TEXT("A Momentary Glance"), TEXT("MEDUSA"), TEXT("CARD-GLANCE"), TEXT("FX-GAZE-BEAM")},
      {TEXT("Winged Frenzy"), TEXT("MEDUSA"), TEXT("CARD-FRENZY"), TEXT("FX-FRENZY")},
      {TEXT("Hiss and Slither"), TEXT("MEDUSA"), TEXT("CARD-HISS"), TEXT("FX-HISS")},
      {TEXT("Beastform"), TEXT("DRACULA"), TEXT("CARD-BEASTFORM"), TEXT(""), true},
      {TEXT("Do My Bidding"), TEXT("DRACULA"), TEXT("CARD-BIDDING"), TEXT(""), true},
      {TEXT("Prey Upon"), TEXT("DRACULA"), TEXT("CARD-PREY-UPON"), TEXT(""), true},
      {TEXT("Mistform"), TEXT("DRACULA"), TEXT("CARD-MISTFORM"), TEXT(""), true},
      {TEXT("Vanish"), TEXT("INVISIBLEMAN"), TEXT("CARD-VANISH"), TEXT(""), true},
      {TEXT("Step Lightly"), TEXT("INVISIBLEMAN"), TEXT("CARD-STEP-LIGHTLY"), TEXT(""), true},
      {TEXT("Into Thin Air"), TEXT("INVISIBLEMAN"), TEXT("CARD-INTO-THIN-AIR"), TEXT(""), true},
      {TEXT("Emerge From Mist"), TEXT("INVISIBLEMAN"), TEXT("CARD-EMERGE-FROM-MIST"), TEXT(""), true},
      {TEXT("Demon King of the Sixth Heaven"), TEXT("ODANOBUNAGA"), TEXT("CARD-DEMON-KING"), TEXT(""), true},
      {TEXT("Spring the Trap"), TEXT("ODANOBUNAGA"), TEXT("CARD-SPRING-THE-TRAP"), TEXT(""), true},
      {TEXT("Reinforce"), TEXT("ODANOBUNAGA"), TEXT("CARD-REINFORCE"), TEXT(""), true},
      {TEXT("Patience and Strategy"), TEXT("ODANOBUNAGA"), TEXT("CARD-PATIENCE-AND-STRATEGY"), TEXT(""), true},
      {TEXT("Piercing Shot"), TEXT("TOMOEGOZEN"), TEXT("CARD-PIERCING-SHOT"), TEXT(""), true},
      {TEXT("A Worthy Opponent"), TEXT("TOMOEGOZEN"), TEXT("CARD-WORTHY-OPPONENT"), TEXT(""), true},
      {TEXT("Flash of Steel"), TEXT("TOMOEGOZEN"), TEXT("CARD-FLASH-OF-STEEL"), TEXT(""), true},
      {TEXT("Refuse to Retreat"), TEXT("TOMOEGOZEN"), TEXT("CARD-REFUSE-TO-RETREAT"), TEXT(""), true},
      {TEXT("The Readiness Is All"), TEXT("HAMLET"), TEXT("CARD-READINESS"), TEXT(""), true, TEXT("ROSENCRANTZ")},
      {TEXT("Blood Will Have Blood"), TEXT("HAMLET"), TEXT("CARD-BLOOD"), TEXT(""), true},
      {TEXT("Queen of the Fairies"), TEXT("TITANIA"), TEXT("CARD-QUEEN"), TEXT(""), true},
      {TEXT("The Moon Looks Down"), TEXT("TITANIA"), TEXT("CARD-MOON"), TEXT(""), true},
      {TEXT("Horror"), TEXT("WILLIAMSHAKESPEARE"), TEXT("CARD-HORROR"), TEXT(""), true,
       TEXT("SHAKESPEAREACTOR")},
      {TEXT("My Kingdom For a Horse"), TEXT("WILLIAMSHAKESPEARE"), TEXT("CARD-KINGDOM"), TEXT(""), true},
      {TEXT("Fire Burn and Cauldron Bubble"), TEXT("WAYWARDSISTER"), TEXT("CARD-CAULDRON"), TEXT(""), true},
      {TEXT("Curious Familiar"), TEXT("WAYWARDSISTER"), TEXT("CARD-CAULDRON"), TEXT(""), true},
      {TEXT("Feeding"), TEXT("CHUPACABRA"), TEXT("CARD-FEEDING"), TEXT(""), true},
      {TEXT("Tooth and Tail"), TEXT("CHUPACABRA"), TEXT("CARD-TOOTH-TAIL"), TEXT(""), true},
      {TEXT("Trick: Freyja's Rescue"), TEXT("LOKI"), TEXT("CARD-TRICK"), TEXT(""), true},
      {TEXT("Trick: Sindri's Bet"), TEXT("LOKI"), TEXT("CARD-TRICK"), TEXT(""), true},
      {TEXT("Trick: Baldr's Downfall"), TEXT("LOKI"), TEXT("CARD-TRICK"), TEXT(""), true},
      {TEXT("Keep Your Hands to Yourself"), TEXT("ANNIECHRISTMAS"), TEXT("CARD-KEEP-HANDS"), TEXT(""), true},
      {TEXT("Quite a Pair"), TEXT("ANNIECHRISTMAS"), TEXT("CARD-QUITE-PAIR"), TEXT(""), true,
       TEXT("CHARLIE")},
      {TEXT("Caught Red-Handed"), TEXT("DRJILLTRENT"), TEXT("CARD-RED-HANDED"), TEXT(""), true,
       TEXT("DAISY")},
      {TEXT("Hypnotist"), TEXT("DRJILLTRENT"), TEXT("CARD-HYPNOTIST"), TEXT(""), true,
       TEXT("DAISY")},
      {TEXT("Queen Anne's Revenge"), TEXT("BLACKBEARD"), TEXT("CARD-REVENGE"), TEXT(""), true},
      {TEXT("Scourge of the Seven Seas"), TEXT("BLACKBEARD"), TEXT("CARD-RANSOM"), TEXT(""), true},
      {TEXT("Parley"), TEXT("BLACKBEARD"), TEXT("CARD-RANSOM"), TEXT(""), true, TEXT("PIRATECREWMAN")},
      {TEXT("Hera's Curiosity"), TEXT("PANDORA"), TEXT("CARD-CURIOSITY"), TEXT(""), true},
      {TEXT("Zeus's Mischief"), TEXT("PANDORA"), TEXT("CARD-TROUBLE"), TEXT(""), true},
      {TEXT("Death Ray"), TEXT("NIKOLATESLA"), TEXT("CARD-DEATH-RAY"), TEXT(""), true},
      {TEXT("The Alternating Current"), TEXT("NIKOLATESLA"), TEXT("CARD-ALTERNATING"), TEXT(""), true},
      {TEXT("Lightning Storm"), TEXT("NIKOLATESLA"), TEXT("CARD-ALTERNATING"), TEXT(""), true},
      {TEXT("Vaporizing Eyebeams"), TEXT("GOLDENBAT"), TEXT("CARD-EYEBEAMS"), TEXT(""), true},
      {TEXT("A Punch to Shake the Earth"), TEXT("GOLDENBAT"), TEXT("CARD-EYEBEAMS"), TEXT(""), true},
      {TEXT("He Laughs at Your Feebleness"), TEXT("GOLDENBAT"), TEXT("CARD-FORTITUDE"), TEXT(""), true},
      {TEXT("Arrive Just in Time"), TEXT("GOLDENBAT"), TEXT("CARD-FORTITUDE"), TEXT(""), true},
      {TEXT("Alpine Fortress"), TEXT("GOLDENBAT"), TEXT("CARD-FORTITUDE"), TEXT(""), true},
      {TEXT("The Big Reveal"), TEXT("HARRYHOUDINI"), TEXT("CARD-REVEAL"), TEXT(""), true},
      {TEXT("A Magician Never Reveals His Secrets"), TEXT("HARRYHOUDINI"), TEXT("CARD-REVEAL"), TEXT(""), true},
      {TEXT("Grand Escape"), TEXT("HARRYHOUDINI"), TEXT("CARD-ESCAPE"), TEXT(""), true},
      {TEXT("All Part of the Show"), TEXT("HARRYHOUDINI"), TEXT("CARD-ESCAPE"), TEXT(""), true, TEXT("BESSHOUDINI")},
      {TEXT("And the Beautiful Bess!"), TEXT("HARRYHOUDINI"), TEXT("CARD-ESCAPE"), TEXT(""), true, TEXT("BESSHOUDINI")},
      {TEXT("Three Wishes"), TEXT("THEGENIE"), TEXT("CARD-WISHES"), TEXT(""), true},
      {TEXT("Wishing For More Wishes"), TEXT("THEGENIE"), TEXT("CARD-WISHES"), TEXT(""), true},
      {TEXT("I Am Freed"), TEXT("THEGENIE"), TEXT("CARD-FREED"), TEXT(""), true},
      {TEXT("Careful What You Wish For"), TEXT("THEGENIE"), TEXT("CARD-FREED"), TEXT(""), true},
      {TEXT("Ruyi Jingo Bang"), TEXT("SUNWUKONG"), TEXT("CARD-STAFF"), TEXT(""), true, TEXT("SUNWUKONGCLONE")},
      {TEXT("Ox Form"), TEXT("SUNWUKONG"), TEXT("CARD-STAFF"), TEXT(""), true, TEXT("SUNWUKONGCLONE")},
      {TEXT("72 Transformations"), TEXT("SUNWUKONG"), TEXT("CARD-TRICKS"), TEXT(""), true, TEXT("SUNWUKONGCLONE")},
      {TEXT("Taunting Laughter"), TEXT("SUNWUKONG"), TEXT("CARD-TRICKS"), TEXT(""), true, TEXT("SUNWUKONGCLONE")},
      {TEXT("Calming Research"), TEXT("DRJEKYLL"), TEXT("CARD-CALM"), TEXT(""), true},
      {TEXT("Distracted Triage"), TEXT("DRJEKYLL"), TEXT("CARD-CALM"), TEXT(""), true},
      {TEXT("Scientific Method"), TEXT("DRJEKYLL"), TEXT("CARD-CALM"), TEXT(""), true},
      {TEXT("Forever Hyde"), TEXT("MRHYDE"), TEXT("CARD-HYDE"), TEXT(""), true},
      {TEXT("Pure Evil"), TEXT("MRHYDE"), TEXT("CARD-HYDE"), TEXT(""), true},
      {TEXT("Recoiling Blow"), TEXT("MRHYDE"), TEXT("CARD-HYDE"), TEXT(""), true},
      {TEXT("Madness Relents"), TEXT("MRHYDE"), TEXT("CARD-HYDE"), TEXT(""), true},
      {TEXT("Rain of Arrows"), TEXT("YENNENGA"), TEXT("CARD-VOLLEY"), TEXT(""), true},
      {TEXT("Surprise Volley"), TEXT("YENNENGA"), TEXT("CARD-VOLLEY"), TEXT(""), true, TEXT("YENNENGAARCHER")},
      {TEXT("Stallion Charge"), TEXT("YENNENGA"), TEXT("CARD-CHARGE"), TEXT(""), true},
      {TEXT("Shield Formation"), TEXT("YENNENGA"), TEXT("CARD-CHARGE"), TEXT(""), true},
      {TEXT("One With The Land"), TEXT("YENNENGA"), TEXT("CARD-CHARGE"), TEXT(""), true},
      {TEXT("Infinity Mirror"), TEXT("BLOODYMARY"), TEXT("CARD-MIRROR"), TEXT(""), true},
      {TEXT("Out Of The Mirror"), TEXT("BLOODYMARY"), TEXT("CARD-MIRROR"), TEXT(""), true},
      {TEXT("Mirror Image"), TEXT("BLOODYMARY"), TEXT("CARD-MIRROR"), TEXT(""), true},
      {TEXT("Speak Three Times"), TEXT("BLOODYMARY"), TEXT("CARD-THREE"), TEXT(""), true},
      {TEXT("Bloody Requiem"), TEXT("BLOODYMARY"), TEXT("CARD-THREE"), TEXT(""), true},
      {TEXT("Achilles' Heel"), TEXT("ACHILLES"), TEXT("CARD-HEEL"), TEXT(""), true},
      {TEXT("Under Achilles' Helm"), TEXT("ACHILLES"), TEXT("CARD-HEEL"), TEXT(""), true},
      {TEXT("Spear Throw"), TEXT("ACHILLES"), TEXT("CARD-SPEAR"), TEXT(""), true},
      {TEXT("Brothers In Arms"), TEXT("ACHILLES"), TEXT("CARD-SPEAR"), TEXT(""), true, TEXT("PATROCLUS")},
      {TEXT("The Ancient Heirloom"), TEXT("BEOWULF"), TEXT("CARD-HEIRLOOM"), TEXT(""), true},
      {TEXT("The War-King"), TEXT("BEOWULF"), TEXT("CARD-HEIRLOOM"), TEXT(""), true},
      {TEXT("Epic Poem"), TEXT("BEOWULF"), TEXT("CARD-HEIRLOOM"), TEXT(""), true},
      {TEXT("The Equal of Grendel"), TEXT("BEOWULF"), TEXT("CARD-GRENDEL"), TEXT(""), true},
      {TEXT("Golden Drinking Horn"), TEXT("BEOWULF"), TEXT("CARD-GRENDEL"), TEXT(""), true},
      {TEXT("What's That In My Basket?"), TEXT("LITTLERED"), TEXT("CARD-BASKET"), TEXT(""), true, nullptr, true},
      {TEXT("Into the Woods"), TEXT("LITTLERED"), TEXT("CARD-BASKET"), TEXT(""), true, nullptr, true},
      {TEXT("Never Leave the Path"), TEXT("LITTLERED"), TEXT("CARD-BASKET"), TEXT(""), true, nullptr, true},
      {TEXT("What Big Eyes You Have"), TEXT("LITTLERED"), TEXT("CARD-EYES"), TEXT(""), true, nullptr, true},
      {TEXT("What Big Ears You Have"), TEXT("LITTLERED"), TEXT("CARD-EYES"), TEXT(""), true, nullptr, true},
      {TEXT("The Wolf's Skin"), TEXT("LITTLERED"), TEXT("CARD-EYES"), TEXT(""), true, TEXT("HUNTSMAN"), true},
      {TEXT("A Hunter's Eye"), TEXT("ROBINHOOD"), TEXT("CARD-HUNTER"), TEXT(""), true},
      {TEXT("Piercing Shot"), TEXT("ROBINHOOD"), TEXT("CARD-HUNTER"), TEXT(""), true},
      {TEXT("Disarming Shot"), TEXT("ROBINHOOD"), TEXT("CARD-HUNTER"), TEXT(""), true},
      {TEXT("Steal From the Rich"), TEXT("ROBINHOOD"), TEXT("CARD-STEAL"), TEXT(""), true},
      {TEXT("Defenders of Sherwood"), TEXT("ROBINHOOD"), TEXT("CARD-STEAL"), TEXT(""), true, TEXT("LITTLEJOHN")},
      {TEXT("Jeet Kune Do:"), TEXT("BRUCELEE"), TEXT("CARD-JKD"), TEXT(""), true, nullptr, true},
      {TEXT("Be Like Water"), TEXT("BRUCELEE"), TEXT("CARD-WATER"), TEXT(""), true},
      {TEXT("One-Inch Punch"), TEXT("BRUCELEE"), TEXT("CARD-WATER"), TEXT(""), true},
      {TEXT("Little Dragon"), TEXT("BRUCELEE"), TEXT("CARD-WATER"), TEXT(""), true},
      {TEXT("The greatest"), TEXT("MUHAMMADALI"), TEXT("CARD-GREATEST"), TEXT(""), true},
      {TEXT("Champion of the world"), TEXT("MUHAMMADALI"), TEXT("CARD-GREATEST"), TEXT(""), true},
      {TEXT("Hard to be humble"), TEXT("MUHAMMADALI"), TEXT("CARD-GREATEST"), TEXT(""), true},
      {TEXT("Ali Shuffle"), TEXT("MUHAMMADALI"), TEXT("CARD-SHUFFLE"), TEXT(""), true},
      {TEXT("Rope-a-dope"), TEXT("MUHAMMADALI"), TEXT("CARD-SHUFFLE"), TEXT(""), true},
      {TEXT("Louisville lip"), TEXT("MUHAMMADALI"), TEXT("CARD-SHUFFLE"), TEXT(""), true},
      {TEXT("The Game is Afoot"), TEXT("SHERLOCKHOLMES"), TEXT("CARD-GAME"), TEXT(""), true},
      {TEXT("Eliminate the Impossible"), TEXT("SHERLOCKHOLMES"), TEXT("CARD-GAME"), TEXT(""), true},
      {TEXT("Elementary"), TEXT("SHERLOCKHOLMES"), TEXT("CARD-DEDUCE"), TEXT(""), true},
      {TEXT("Confirm Suspicion"), TEXT("SHERLOCKHOLMES"), TEXT("CARD-DEDUCE"), TEXT(""), true},
      {TEXT("Deduce Strategy"), TEXT("SHERLOCKHOLMES"), TEXT("CARD-DEDUCE"), TEXT(""), true},
      {TEXT("Voyage "), TEXT("SINBAD"), TEXT("CARD-VOYAGE"), TEXT(""), true, nullptr, true},
      {TEXT("Riches Beyond Compare"), TEXT("SINBAD"), TEXT("CARD-FORTUNE"), TEXT(""), true},
      {TEXT("Toil and Danger"), TEXT("SINBAD"), TEXT("CARD-FORTUNE"), TEXT(""), true},
      {TEXT("By Fortune and Fate"), TEXT("SINBAD"), TEXT("CARD-FORTUNE"), TEXT(""), true, TEXT("THEPORTER")},
      {TEXT("The Other Side of the Mushroom"), TEXT("ALICE"), TEXT("CARD-MUSHROOM"), TEXT(""), true},
      {TEXT("Drink Me"), TEXT("ALICE"), TEXT("CARD-MUSHROOM"), TEXT(""), true},
      {TEXT("Eat Me"), TEXT("ALICE"), TEXT("CARD-MUSHROOM"), TEXT(""), true},
      {TEXT("Snicker-Snack"), TEXT("ALICE"), TEXT("CARD-VORPAL"), TEXT(""), true},
      {TEXT("O Frabjous Day!"), TEXT("ALICE"), TEXT("CARD-VORPAL"), TEXT(""), true},
      {TEXT("Larger Than Life"), TEXT("BIGFOOT"), TEXT("CARD-LARGER"), TEXT(""), true},
      {TEXT("Savagery"), TEXT("BIGFOOT"), TEXT("CARD-LARGER"), TEXT(""), true},
      {TEXT("Crash Through the Trees"), TEXT("BIGFOOT"), TEXT("CARD-CRASH"), TEXT(""), true},
      {TEXT("Jackalope Horns"), TEXT("BIGFOOT"), TEXT("CARD-CRASH"), TEXT(""), true, TEXT("JACKALOPE")},
      {TEXT("Strength of the pack"), TEXT("ANCIENTLESHEN"), TEXT("CARD-PACK"), TEXT(""), true},
      {TEXT("Disturbing howls"), TEXT("ANCIENTLESHEN"), TEXT("CARD-PACK"), TEXT(""), true, TEXT("WOLF")},
      {TEXT("Vanish into murder"), TEXT("ANCIENTLESHEN"), TEXT("CARD-MURDER"), TEXT(""), true},
      {TEXT("Flock of birds"), TEXT("ANCIENTLESHEN"), TEXT("CARD-MURDER"), TEXT(""), true},
      {TEXT("Angelus, Scourge of Europe"), TEXT("ANGEL"), TEXT("CARD-ANGELUS"), TEXT(""), true},
      {TEXT("Cursed with a Soul"), TEXT("ANGEL"), TEXT("CARD-ANGELUS"), TEXT(""), true},
      {TEXT("Killer of the Dead"), TEXT("ANGEL"), TEXT("CARD-SLAYER"), TEXT(""), true},
      {TEXT("Brooding"), TEXT("ANGEL"), TEXT("CARD-SLAYER"), TEXT(""), true},
      {TEXT("The Rogue Slayer"), TEXT("ANGEL"), TEXT("CARD-SLAYER"), TEXT(""), true, TEXT("FAITH")},
      {TEXT("Feint"), TEXT(""), TEXT(""), TEXT("CRD-CANCEL")},
      {TEXT("Clutching Claws"), TEXT(""), TEXT(""), TEXT("FX-CLAWS")},
  };
  for (const FSignatureCard& C : Cards) {
    const bool bMatch = C.bPrefixMatch ? CardName.StartsWith(C.Name, ESearchCase::IgnoreCase)
                                       : CardName.Equals(C.Name, ESearchCase::IgnoreCase);
    if (!bMatch) continue;
    const bool bSisterSignature = FCString::Strcmp(C.Speaker, TEXT("WAYWARDSISTER")) == 0 &&
                                  S08AudioBank::IsWaywardSister(FighterKey);
    if (C.bRequireSpeaker && FighterKey != C.Speaker && !bSisterSignature &&
        (!C.AlternateFighter || FighterKey != C.AlternateFighter)) continue;
    if (!*C.Fx && !S08AudioBank::Find(FString::Printf(TEXT("VO-%s-%s"), C.Speaker, C.Event))) continue;
    return &C;
  }
  return nullptr;
}

// AUD-P1-22 / AUD-ARC-04: stop and destroy owned UAudioComponents instead of leaking registered components.
void DestroyAudioComp(TObjectPtr<UAudioComponent>& Comp) {
  if (!Comp) return;
  Comp->Stop();
  Comp->DestroyComponent();
  Comp = nullptr;
}

// AUD-P1-22: truly silence muted/0% buses (pause at 0.0 instead of leaving a -60 dB floor at 0.001).
void ApplyManagedAudioGain(UAudioComponent* Comp, float Gain) {
  if (!Comp) return;
  if (Gain <= KINDA_SMALL_NUMBER) {
    Comp->SetVolumeMultiplier(0.0f);
    if (!Comp->bIsPaused) Comp->SetPaused(true);
  } else {
    if (Comp->bIsPaused) Comp->SetPaused(false);
    Comp->SetVolumeMultiplier(Gain);
  }
}

bool IsPerMatchAudioAssetPath(const FString& SoftPath) {
  return SoftPath.Contains(TEXT("/Audio/VO/"), ESearchCase::IgnoreCase) ||
         SoftPath.Contains(TEXT("/Audio/Music/MUS_MAP_"), ESearchCase::IgnoreCase) ||
         SoftPath.Contains(TEXT("/Audio/Ambience/"), ESearchCase::IgnoreCase);
}
}  // namespace

// ---------------------------------------------------------------- loading and plain playback

USoundBase* AS08FlowGameMode::LoadAudio(const FString& SoftPath) {
  if (SoftPath.IsEmpty()) return nullptr;
  TObjectPtr<UObject>* Cached = CueSoundAssets.Find(SoftPath);
  if (!Cached) {
    USoundBase* Loaded = LoadObject<USoundBase>(nullptr, *SoftPath);
    if (!Loaded) UE_LOG(LogS08Audio, Warning, TEXT("audio %s did not load"), *SoftPath);
    Cached = &CueSoundAssets.Add(SoftPath, Loaded);
  }
  return Cast<USoundBase>(Cached->Get());
}

void AS08FlowGameMode::PlayBankSfx(const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag, float GainMul) {
  const FString Path = CueSound.PickVariant(BankId);
  USoundBase* Sound = LoadAudio(Path);
  const float Gain = CueSound.ClassGain(SoundClass) * GainMul;
  FS08Trace::Write(FString::Printf(TEXT("SFX bank=%s tag=%s class=%s t=%lld sound=%s gain=%.2f"), *BankId, Tag,
                                   SoundClass, static_cast<long long>(NowMs()),
                                   Sound ? *S08SoundRows::ShortName(Path) : TEXT("missing"),
                                   CueSound.GetAudio().MasterGain() * Gain));
  if (Sound && Gain > 0.0f) UGameplayStatics::PlaySound2D(this, Sound, Gain, 1.0f, 0.0f, nullptr, nullptr, false);
  // AU-S5: an effect with a voice layer (the hiss, the prophecy whisper, the gaze whisper) plays it with the effect,
  // on the voice bus
  if (BankId.StartsWith(TEXT("FX-")) && !BankId.EndsWith(TEXT("-VOICE"))) {
    const FString Layer = BankId + TEXT("-VOICE");
    if (S08AudioBank::Find(Layer)) PlayBankSfx(Layer, TEXT("VO"), TEXT("voice"));
  }
}

void AS08FlowGameMode::PlayCueBank(const TCHAR* CueId, const FString& Subject, int32 Seq, const FString& BankId) {
  FS08SoundRequest Request;
  Request.Point = ES08SoundPoint::Cue;
  Request.CueId = CueId;
  Request.Subject = Subject;
  Request.Seq = Seq;
  Request.EventMs = NowMs();
  Request.BankId = BankId;
  PlayCueSound(Request);
}

void AS08FlowGameMode::DelaySound(int32 InMs, const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag) {
  FS08DelayedSound D;
  D.DueMs = NowMs() + InMs;
  D.BankId = BankId;
  D.SoundClass = SoundClass;
  D.Tag = Tag;
  DelayedSounds.Add(D);
}

// ---------------------------------------------------------------- runtime

void AS08FlowGameMode::InitAudioRuntime() {
#if !UE_BUILD_SHIPPING
  FParse::Value(FCommandLine::Get(), TEXT("S08AudioRecord="), AudioRecordFile);
#endif
  InstallMasterLimiter();
  const int32 Seed = 0x5EED;
  Vo.NewMatch(Seed);
  AudioRng.Initialize(Seed);
  if (GEngine && GEngine->GameViewport && !SubtitleBox.IsValid()) {
    SubtitleBox = SNew(SBox)
                      .HAlign(HAlign_Center)
                      .VAlign(VAlign_Bottom)
                      .Padding(FMargin(0.0f, 0.0f, 0.0f, 210.0f))
                      .Visibility(EVisibility::Collapsed)[SAssignNew(SubtitleText, STextBlock)
                                                              .Font(FCoreStyle::GetDefaultFontStyle("Bold", 20))
                                                              .ColorAndOpacity(FLinearColor(0.97f, 0.95f, 0.88f))
                                                              .ShadowOffset(FVector2D(1.5f, 1.5f))
                                                              .ShadowColorAndOpacity(FLinearColor(0, 0, 0, 0.85f))
                                                              .Justification(ETextJustify::Center)
                                                              .WrapTextAt(900.0f)];
    GEngine->GameViewport->AddViewportWidgetContent(SubtitleBox.ToSharedRef(), 40);
  }
}

void AS08FlowGameMode::ShutdownAudioRuntime() {
  StopAudioRecording(TEXT("end"));
  DestroyAudioComp(MusicL1);
  DestroyAudioComp(MusicL2);
  DestroyAudioComp(VoAudio);
  for (TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
    DestroyAudioComp(Bed);
  }
  AmbBeds.Reset();
  Ambience.Stop();
  CueSoundAssets.Reset();
  bVoPlaying = false;
  RemoveMasterLimiter();
  if (GEngine && GEngine->GameViewport && SubtitleBox.IsValid()) {
    GEngine->GameViewport->RemoveViewportWidgetContent(SubtitleBox.ToSharedRef());
  }
  SubtitleBox.Reset();
  SubtitleText.Reset();
}

void AS08FlowGameMode::StartTheme(const FString& Theme) {
  DestroyAudioComp(MusicL1);
  DestroyAudioComp(MusicL2);
  if (Theme.IsEmpty()) return;
  USoundBase* L1 = LoadAudio(CueSound.PickVariant(Theme + TEXT("-L1")));
  USoundBase* L2 = LoadAudio(CueSound.PickVariant(Theme + TEXT("-L2")));
  // both layers start in this frame: the same audio render block, sample-aligned (02 §2.3)
  const float InitVol = CueSound.ClassGain(TEXT("Music")) > KINDA_SMALL_NUMBER ? 0.001f : 0.0f;
  if (L1) MusicL1 = UGameplayStatics::CreateSound2D(this, L1, InitVol, 1.0f, 0.0f, nullptr, false, false);
  if (L2) MusicL2 = UGameplayStatics::CreateSound2D(this, L2, InitVol, 1.0f, 0.0f, nullptr, false, false);
  if (MusicL1) MusicL1->Play();
  if (MusicL2) MusicL2->Play();
  FS08Trace::Write(FString::Printf(TEXT("MUSIC theme=%s t=%lld l1=%s l2=%s"), *Theme, static_cast<long long>(NowMs()),
                                   L1 ? TEXT("ok") : TEXT("missing"), L2 ? TEXT("ok") : TEXT("missing")));
}

void AS08FlowGameMode::FlushPendingHits() {
  // hits of this frame: one sound, the rest grouped (02 §4.5). Called at the end of the frame (HandleEndFrame), after
  // every presentation of the tick (the deferred cascade damage comes late in Tick) - the sound stays in its frame.
  if (!PendingHits.Num()) return;
  TArray<FString> Lines;
  const int64 Now = NowMs();
  const bool bMulti = PendingHits.Num() > 1;
  bool bExhaust = bMulti;
  for (const FS08PendingHit& H : PendingHits) bExhaust &= !H.bStaged && H.Damage == 2;
  for (int32 I = 0; I < PendingHits.Num(); ++I) {
    FS08SoundRequest R = PendingHits[I].Request;
    if (I == 0) {
      if (bMulti) R.BankId = bExhaust ? TEXT("CMB-EXHAUST") : TEXT("CMB-HIT-MULTI");
      PlayCueSound(R);
    } else {
      CueSound.Grouped(R, Now, Lines);
    }
  }
  PendingHits.Reset();
  WriteCueLines(Lines);
}

void AS08FlowGameMode::TickAudioRuntime() {
  const int64 Now = NowMs();
  TArray<FString> Lines;
  // delayed one-shots (dissolve after the settle, VO answers, the result lines)
  for (int32 I = 0; I < DelayedSounds.Num();) {
    if (DelayedSounds[I].DueMs > Now) {
      ++I;
      continue;
    }
    const FS08DelayedSound D = DelayedSounds[I];
    DelayedSounds.RemoveAt(I);
    if (D.SoundClass == TEXT("VO")) {
      if (D.VoiceOwnerId.IsEmpty()) OfferVoLine(D.BankId, D.Tag, D.bAnswer);
      else OfferTeamVoLine(D.BankId, D.Tag, D.VoiceOwnerId, D.bAnswer);
    } else {
      PlayBankSfx(D.BankId, *D.SoundClass, *D.Tag);
    }
  }
  // AU-S5: the gaze request waits for the end of a combat staging (the head opens "after combat")
  if (bAudioGazeRequestDue && !CombatStage.IsActive()) {
    bAudioGazeRequestDue = false;
    PlayBankSfx(TEXT("FX-GAZE-REQUEST"), TEXT("SFX"), TEXT("gaze"));
  }
  if (bAudioRecording && AudioRecordStopMs > 0 && Now >= AudioRecordStopMs) StopAudioRecording(TEXT("result"));
  TickAudioWatchers();
  // music
  const FS08MusicMix Mix = Music.Mix(Now);
  if (Mix.bThemeChanged) StartTheme(Mix.Theme);
  const float MusicBus = CueSound.ClassGain(TEXT("Music"));
  ApplyManagedAudioGain(MusicL1, Mix.L1 * MusicBus);
  ApplyManagedAudioGain(MusicL2, Mix.L2 * MusicBus);
  for (const FString& Sting : Music.TakeStings()) {
    if (Sting == TEXT("STG-MATCH-START") || Sting.StartsWith(TEXT("STG-SIDEKICK")) || Sting == TEXT("STG-HAND-LIMIT")) {
      PlayBankSfx(Sting, Sting == TEXT("STG-HAND-LIMIT") ? TEXT("UI") : TEXT("Music"), TEXT("sting"));
    }
    // the result sting is the CUE-016 sound (PlayResultSting)
  }
  // VO end: the component stopped (the director then takes the next line, the music duck releases)
  if (bVoPlaying && (!VoAudio || !VoAudio->IsPlaying())) {
    DestroyAudioComp(VoAudio);
    bVoPlaying = false;
    Vo.Finished(Now);
    Music.SetVoActive(false, Now);
  }
  // subtitles
  if (SubtitleBox.IsValid() && SubtitleUntilMs > 0 && Now >= SubtitleUntilMs) {
    SubtitleBox->SetVisibility(EVisibility::Collapsed);
    SubtitleUntilMs = 0;
  }
  // ambience: beds follow the bus volume and the combat duck; spots on their schedule
  const float AmbDuck = Music.GetState() == ES08MusicState::Combat ? 0.63f      // -4 dB
                        : Music.GetState() == ES08MusicState::HeroFallen ? 0.5f  // -6 dB
                                                                         : 1.0f;
  const float AmbBus = CueSound.ClassGain(TEXT("Ambience"));
  for (const TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
    ApplyManagedAudioGain(Bed, AmbBus * AmbDuck);
  }
  if (!bBench && AmbBeds.Num()) {
    for (const FString& Spot : Ambience.TakeDue(Now, Lines)) PlayBankSfx(Spot, TEXT("Ambience"), TEXT("spot"), AmbDuck);
  }
  // idle: 45 s of the own turn without an input (02 §3.2), at most once per turn
  if (bAudioMatchStarted && Hud.bViewerTurn && !Hud.bGameOver && !bIdleOffered && AudioLastInputMs > 0 &&
      Now - AudioLastInputMs > 45000 && AudioIdleCount < 3) {
    bIdleOffered = true;
    ++AudioIdleCount;
    const FString ActiveKey = HeroKeyOfOwner(ViewerIdNow());
    OfferTeamVoLine(TEXT("IDLE"), ActiveKey.IsEmpty() ? AudioOwnHeroKey : ActiveKey, ViewerIdNow());
  }
  WriteCueLines(Lines);
}

// ---------------------------------------------------------------- VO

void AS08FlowGameMode::OfferVoLine(const FString& Event, const FString& SpeakerKey, bool bAnswer, int32 HarpyIndex) {
  if (SpeakerKey.IsEmpty() || bBench) return;
  if (!S08AudioCues::HasVoBankAsset(SpeakerKey, Event, HarpyIndex)) return;
  FS08VoOffer Offer;
  Offer.Event = Event;
  Offer.Speaker = SpeakerKey;
  Offer.HarpyIndex = HarpyIndex;
  Offer.TMs = NowMs();
  Offer.SpeedMul = CombatSpeedMul();
  Offer.bAnswer = bAnswer;
  const FS08VoDirector VoBefore = Vo;
  TArray<FString> Lines;
  const FS08VoDecision D = Vo.Offer(Offer, Lines);
  WriteCueLines(Lines);
  if (!D.bPlay) return;
  USoundBase* Sound = LoadAudio(D.Path);
  if (!Sound) {
    Vo = VoBefore;
    return;
  }
  const float Gain = CueSound.ClassGain(TEXT("VO"));
  if (Gain <= 0.0f) {
    if (!bVoPlaying) Vo.Finished(NowMs());
    return;
  }
  DestroyAudioComp(VoAudio);
  VoAudio = UGameplayStatics::CreateSound2D(this, Sound, Gain, 1.0f, 0.0f, nullptr, false, false);
  if (!VoAudio) {
    bVoPlaying = false;
    Vo.Finished(NowMs());
    return;
  }
  VoAudio->Play();
  bVoPlaying = true;
  const int32 LenMs = FMath::RoundToInt(Sound->GetDuration() * 1000.0f);
  Vo.Started(NowMs(), LenMs);
  Music.SetVoActive(true, NowMs());
  // subtitles (UI-ACC-015): the speaker and the line in the interface language; efforts and cries have none
  const FS08AudioSettings& Audio = CueSound.GetAudio();
  if (SubtitleBox.IsValid() && SubtitleText.IsValid() && Audio.bSubtitles) {
    const bool bRu = FInternationalization::Get().GetCurrentCulture()->GetTwoLetterISOLanguageName() == TEXT("ru");
    FString Text = bRu ? D.Ru : D.En;
    if (Text.IsEmpty() && Audio.bDescribeSounds && SpeakerKey == TEXT("HARPY")) {
      Text = bRu ? TEXT("[Гарпия кричит]")
                 : TEXT("[Harpy shrieks]");
    }
    if (!Text.IsEmpty()) {
      const FString Shown = SpeakerKey == TEXT("HARPY") ? Text : SpeakerName(SpeakerKey, bRu) + TEXT(": ") + Text;
      SubtitleText->SetText(FText::FromString(Shown));
      SubtitleBox->SetVisibility(EVisibility::HitTestInvisible);
      SubtitleUntilMs = NowMs() + LenMs + 500;
      // VS-4 HB-41: the UMG capsule (UUmHudSubtitle) shows the line - the Slate box only on -S08SlateHud=sub
      if (UmHudShowSubtitle(SpeakerKey == TEXT("HARPY") ? FString() : SpeakerName(SpeakerKey, bRu), Text, LenMs + 500)) {
        SubtitleBox->SetVisibility(EVisibility::Collapsed);
      }
      FS08Trace::Write(FString::Printf(TEXT("VO subtitle line=%s until=%lld"), *D.LineId,
                                       static_cast<long long>(SubtitleUntilMs)));
    } else if (SubtitleUntilMs > 0) {
      SubtitleBox->SetVisibility(EVisibility::Collapsed);
      UmHudHideSubtitle();
      SubtitleUntilMs = 0;
      FS08Trace::Write(FString::Printf(TEXT("VO subtitle clear line=%s"), *D.LineId));
    }
  }
}

void AS08FlowGameMode::OfferTeamVoLine(const FString& Event, const FString& TeamKey, const FString& OwnerId,
                                       bool bAnswer) {
  if (!S08AudioBank::IsWaywardSister(TeamKey)) {
    OfferVoLine(Event, TeamKey, bAnswer);
    return;
  }
  if (OwnerId.IsEmpty()) return;
  const TArray<FString> Speakers = S08AudioBank::LivingSisterVoices(Fighters, OwnerId, Event);
  if (Speakers.Num() > 0) OfferVoLine(Event, Speakers[AudioRng.RandRange(0, Speakers.Num() - 1)], bAnswer);
}

FString AS08FlowGameMode::AudioKeyOf(const FString& FighterId, int32* OutHarpyIndex) const {
  const FS08BoardFighter* F =
      Fighters.FindByPredicate([&FighterId](const FS08BoardFighter& E) { return E.Id == FighterId; });
  if (!F) return FString();
  const FString Key = S08AudioBank::CharacterKey(F->Name.IsEmpty() ? F->Label : F->Name);
  if (OutHarpyIndex && Key == TEXT("HARPY")) {
    *OutHarpyIndex = S08HeroesV2::HarpyNumber(*F);  // AN-31: one number rule - the tag, the disc and the audio key
  }
  return Key;
}

FString AS08FlowGameMode::HeroKeyOfOwner(const FString& OwnerId) const {
  for (const FS08BoardFighter& F : Fighters) {
    if (F.OwnerId != OwnerId || !F.bIsHero) continue;
    if (F.HeroSlug == TEXT("the-wayward-sisters")) return TEXT("WAYWARDSISTER");
    if (F.HeroSlug == TEXT("jekyll-hyde")) {
      return S08AudioBank::CharacterKey(F.Name.IsEmpty() ? TEXT("Jekyll & Hyde") : F.Name);
    }
    return S08AudioBank::CharacterKey(F.Name.IsEmpty() ? F.Label : F.Name);
  }
  return FString();
}

// ---------------------------------------------------------------- presentation hooks

void AS08FlowGameMode::AudioOnApplied(const FS08Snapshot& Snapshot, const TArray<FS08BoardFighter>& Before) {
  const int64 Now = NowMs();
  TArray<FString> Lines;
  const FString Viewer = ViewerIdNow();
  // a new game in the same process (back to the lobby, another room): the per-match audio starts over
  const FString GameId = Flow.IsValid() ? Flow->GetRoom().GameId : FString();
  if (bAudioMatchStarted && !GameId.IsEmpty() && GameId != AudioMatchGameId) ResetAudioMatch();
  const bool bContinuingMatch = bAudioMatchStarted;
  // match start: the first applied board with both heroes
  if (!bAudioMatchStarted && Fighters.Num() && !Viewer.IsEmpty()) {
    AudioOwnHeroKey = HeroKeyOfOwner(Viewer);
    FString OppKey;
    FString OppOwnerId;
    for (const FS08BoardFighter& F : Fighters) {
      if (F.bIsHero && F.OwnerId != Viewer) {
        OppOwnerId = F.OwnerId;
        OppKey = HeroKeyOfOwner(OppOwnerId);
      }
    }
    if (!AudioOwnHeroKey.IsEmpty()) {
      bAudioMatchStarted = true;
      AudioMatchGameId = GameId;
      // AUD-P2-13: prefer canonical profile id / board catalog English name before legacy CUID lookup.
      FString Board = BoardActor ? BoardActor->GetArtProfileId() : FString();
      if (S08Ambience::MapKeyOf(Board).IsEmpty() && Flow.IsValid()) {
        const FString& RoomBoardId = Flow->GetRoom().BoardId;
        const FString KeyName = Flow->GetBoardKeyName(RoomBoardId);
        Board = !S08Ambience::MapKeyOf(KeyName).IsEmpty() ? KeyName : RoomBoardId;
      }
      AudioMapKey = S08Ambience::MapKeyOf(Board);
      Vo.NewMatch(Snapshot.SequenceNumber * 7919 + 17);
      const bool bPlayIntro = Snapshot.SequenceNumber <= 1 && (!Flow.IsValid() || !Flow->GetRoom().bResuming);
      if (!bBench) {
        Music.StartMatch(AudioMapKey.IsEmpty() ? TEXT("MARMOREAL") : AudioMapKey, Now, Lines, bPlayIntro);
        StartAmbience(AudioMapKey, Lines);
        StartAudioRecording();
        if (bPlayIntro) {
          // CRD-SHUFFLE + BRD-SETUP: opening deck preparation, then the figures take their cells.
          DelaySound(150, TEXT("CRD-SHUFFLE"), TEXT("SFX"), TEXT("setup"));
          for (const int32 Ms : S08AudioCues::SetupDelays(Fighters.Num())) {
            DelaySound(Ms, TEXT("BRD-SETUP"), TEXT("SFX"), TEXT("setup"));
          }
        }
      }
      if (!bBench && bPlayIntro) {
        const FString Matchup = OppKey.IsEmpty() ? FString() : FString::Printf(TEXT("MATCHUP-%s"), *OppKey);
        const bool bMatchup = !Matchup.IsEmpty() && S08AudioCues::UseMatchupIntro(GameId) &&
                              S08AudioCues::HasVoBankAsset(AudioOwnHeroKey, Matchup) &&
                              S08AudioBank::VoLines().ContainsByPredicate([&](const FS08VoLine& L) {
                                return L.Fighter == AudioOwnHeroKey && L.Event == Matchup;
                              });
        DelaySoundVo(bMatchup ? Matchup : FString(TEXT("MATCH-START")), AudioOwnHeroKey, 2600, false, Viewer);
        if (!OppKey.IsEmpty()) DelaySoundVo(TEXT("MATCH-START"), OppKey, 5200, true, OppOwnerId);
      }
      AudioLastInputMs = Now;
    }
  }
  // own hand grows: the draw (CUE-005; the starting hand cascades, at most 2 at once - the concurrency of the row);
  // deck grows mid-match: cards shuffled / returned into a deck (CRD-SHUFFLE).
  bool bDeckShuffled = false;
  if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
    if (AudioOwnHand >= 0 && Own->HandCount > AudioOwnHand) {
      const int32 N = FMath::Min(Own->HandCount - AudioOwnHand, 6);
      PlayCueBank(TEXT("CUE-005"), TEXT("hand.own"), Snapshot.SequenceNumber, FString());
      for (int32 I = 1; I < N; ++I) DelaySound(I * 170, TEXT("CRD-DRAW"), TEXT("SFX"), TEXT("draw"));
    }
    if (bContinuingMatch && AudioOwnDeck >= 0 && Own->DeckCount > AudioOwnDeck) bDeckShuffled = true;
    AudioOwnHand = Own->HandCount;
    AudioOwnDeck = Own->DeckCount;
  }
  if (const FS09PlayerPanel* Opp = Hud.OpponentPanel()) {
    if (AudioOppHand >= 0 && Opp->HandCount > AudioOppHand) {
      PlayCueBank(TEXT("CUE-005"), TEXT("hand.opp"), Snapshot.SequenceNumber, FString());
    }
    if (bContinuingMatch && AudioOppDeck >= 0 && Opp->DeckCount > AudioOppDeck) bDeckShuffled = true;
    AudioOppHand = Opp->HandCount;
    AudioOppDeck = Opp->DeckCount;
  }
  if (bDeckShuffled && !bBench) PlayBankSfx(TEXT("CRD-SHUFFLE"), TEXT("SFX"), TEXT("shuffle"));
  // Announce new public hero effects and heals. The starting snapshot is announced by the match intro.
  for (const FS08BoardFighter& After : Fighters) {
    const FS08BoardFighter* B =
        Before.FindByPredicate([&After](const FS08BoardFighter& E) { return E.Id == After.Id; });
    if (bContinuingMatch && B && After.HeroSlug == TEXT("the-wayward-sisters") &&
        AudioKeyOf(After.Id) == TEXT("WAYWARDSISTER")) {
      const FString* Brew = After.Effects.FindByPredicate([](const FString& Effect) {
        return Effect.StartsWith(TEXT("brew-")) && Effect.Contains(TEXT(","));
      });
      if (Brew && !B->Effects.Contains(*Brew)) {
        OfferTeamVoLine(TEXT("ABILITY"), TEXT("WAYWARDSISTER"), After.OwnerId);
      }
    }
    if (bContinuingMatch && B && After.bIsHero && After.IsAliveBlocker()) {
      const auto GainedEffect = [&After, B](const TCHAR* Effect) {
        return After.Effects.Contains(Effect) && !B->Effects.Contains(Effect);
      };
      if (After.HeroSlug == TEXT("shakespeare") && After.Effects.ContainsByPredicate([B](const FString& Effect) {
            return Effect.StartsWith(TEXT("sonnet-completed-")) && !B->Effects.Contains(Effect);
          })) {
        OfferVoLine(TEXT("ABILITY"), TEXT("WILLIAMSHAKESPEARE"));
      } else if (After.OwnerId == Snapshot.CurrentTurnPlayerId && After.HeroSlug == TEXT("hamlet")) {
        bool bAnswered = GainedEffect(TEXT("hamletManeuverDraw"));
        if (!bAnswered && GainedEffect(TEXT("turnAttackBonus"))) {
          // Other cards can grant an attack bonus. The Question creates its own damage choice.
          TArray<FS08PendingEffect> Pending;
          FS08Contracts::PendingEffects(Snapshot, Pending);
          bAnswered = Pending.ContainsByPredicate([&After](const FS08PendingEffect& Effect) {
            return Effect.PlayerId == After.OwnerId && Effect.Id.StartsWith(TEXT("hamlet-question-damage:"));
          });
        }
        if (bAnswered) OfferVoLine(TEXT("ABILITY"), TEXT("HAMLET"));
      } else if (After.OwnerId == Snapshot.CurrentTurnPlayerId && After.HeroSlug == TEXT("titania") &&
                 After.Effects.ContainsByPredicate([B](const FString& Effect) {
                   return Effect.StartsWith(TEXT("glamour-")) && !B->Effects.Contains(Effect);
                 })) {
        OfferVoLine(TEXT("ABILITY"), TEXT("TITANIA"));
      } else if (After.HeroSlug == TEXT("nikola-tesla") &&
                 After.Effects.ContainsByPredicate([B](const FString& Effect) {
                   return Effect.StartsWith(TEXT("COILS ")) && !B->Effects.Contains(Effect);
                 })) {
        OfferVoLine(TEXT("ABILITY"), TEXT("NIKOLATESLA"));
      } else if (After.HeroSlug == TEXT("jekyll-hyde") && !After.Name.IsEmpty() && !B->Name.IsEmpty() &&
                 After.Name != B->Name) {
        OfferVoLine(TEXT("ABILITY"), AudioKeyOf(After.Id));
      } else if (After.HeroSlug == TEXT("beowulf") &&
                 After.Effects.ContainsByPredicate([B](const FString& Effect) {
                   return Effect.StartsWith(TEXT("RAGE ")) && !B->Effects.Contains(Effect);
                 })) {
        OfferVoLine(TEXT("ABILITY"), TEXT("BEOWULF"));
      } else if (After.HeroSlug == TEXT("little-red") &&
                 After.Effects.ContainsByPredicate([B](const FString& Effect) {
                   return Effect.StartsWith(TEXT("BASKET ")) && !B->Effects.Contains(Effect);
                 })) {
        OfferVoLine(TEXT("ABILITY"), TEXT("LITTLERED"));
      } else if (After.HeroSlug == TEXT("alice")) {
        // AUD-P1-18: Alice size lives in metadata.heroStances[playerId] ('big'/'small'); keep effects fallback.
        const FString NewStance = FS08Contracts::HeroStanceForPlayer(Snapshot, After.OwnerId);
        const FString OldStance = bHasPrevApplied ? FS08Contracts::HeroStanceForPlayer(PrevApplied, After.OwnerId)
                                                  : FString();
        const bool bStanceChanged =
            !NewStance.IsEmpty() && !OldStance.IsEmpty() && !NewStance.Equals(OldStance, ESearchCase::IgnoreCase);
        const bool bLegacyEffectChanged = After.Effects.ContainsByPredicate([B](const FString& Effect) {
          return (Effect.Equals(TEXT("BIG"), ESearchCase::IgnoreCase) ||
                  Effect.Equals(TEXT("SMALL"), ESearchCase::IgnoreCase)) &&
                 !B->Effects.Contains(Effect);
        });
        if (bStanceChanged || bLegacyEffectChanged) {
          OfferVoLine(TEXT("ABILITY"), TEXT("ALICE"));
        }
      }
    }
    if (B && After.Health > B->Health && !After.bDefeated && !B->bDefeated && B->Health > 0) {  // a revive is no heal
      const bool bGrail = After.Health == 8 && B->Health <= 4 && AudioKeyOf(After.Id) == TEXT("ARTHUR");
      PlayCueBank(TEXT("CUE-012"), After.Id, Snapshot.SequenceNumber,
                  bGrail ? TEXT("CMB-HEAL-GRAIL") : TEXT("CMB-HEAL"));
      if (bGrail) OfferVoLine(TEXT("CARD-GRAIL"), TEXT("ARTHUR"));
    }
  }
  // the hand limit discard (DE-024 draft): the short harp gesture once per draft
  const bool bDiscardDraft = CommandUi.Mode == ES09CommandMode::DiscardDraft;
  // the draft reopens with every re-apply of the same state (WS push + HTTP refetch): once per 20 s at most
  if (bDiscardDraft && !bAudioDiscardDraft && Now - AudioHandLimitMs > 20000) {
    AudioHandLimitMs = Now;
    Music.Sting(TEXT("STG-HAND-LIMIT"), 1000, Now, Lines);
  }
  bAudioDiscardDraft = bDiscardDraft;
  WriteCueLines(Lines);
}

void AS08FlowGameMode::StartAmbience(const FString& MapKey, TArray<FString>& OutLines) {
  for (TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
    DestroyAudioComp(Bed);
  }
  AmbBeds.Reset();
  const FS08AmbPlan Plan = S08Ambience::PlanFor(MapKey);
  Ambience.Start(Plan, NowMs(), OutLines);
  const float AmbBus = CueSound.ClassGain(TEXT("Ambience"));
  for (const FString& Id : Plan.Beds) {
    if (USoundBase* Bed = LoadAudio(CueSound.PickVariant(Id))) {
      UAudioComponent* C = UGameplayStatics::CreateSound2D(this, Bed, AmbBus, 1.0f, 0.0f, nullptr, false, false);
      if (C) {
        if (AmbBus > KINDA_SMALL_NUMBER) {
          C->FadeIn(2.0f, AmbBus);
        } else {
          C->Play();
          ApplyManagedAudioGain(C, 0.0f);
        }
        AmbBeds.Add(C);
      }
    }
  }
}

void AS08FlowGameMode::AudioOnAttackDeclared(const FString& AttackerId, int32 Seq, bool bAbilityBoost) {
  TArray<FString> Lines;
  Music.CombatBegin(NowMs(), Lines);
  WriteCueLines(Lines);
  PlayCueBank(TEXT("CUE-008"), AttackerId, Seq, FString());
  int32 Harpy = 1;
  const FString Key = AudioKeyOf(AttackerId, &Harpy);
  // AU-S5 CUE-014: Arthur's ability boost - the attacker knows it now; the defender hears it at the reveal (the boost
  // card id is stripped from its combat info)
  bAudioBoostDeclared = bAbilityBoost && Key == TEXT("ARTHUR");
  FS08Trace::Write(FString::Printf(TEXT("AUDIO attack seq=%d key=%s abilityBoost=%d"), Seq, Key.IsEmpty() ? TEXT("-") : *Key,
                                   bAbilityBoost ? 1 : 0));
  if (bAudioBoostDeclared) PlayCueBank(TEXT("CUE-014"), AttackerId, Seq, TEXT("FX-ARTHUR-BOOST"));
  OfferVoLine(TEXT("ATTACK"), Key, false, Harpy);
}

void AS08FlowGameMode::AudioOnDefensePlayed(const FString& TargetId, int32 Seq) {
  PlayCueBank(TEXT("CUE-009"), TargetId, Seq, FString());
  int32 Harpy = 1;
  const FString Key = AudioKeyOf(TargetId, &Harpy);
  if (Key != TEXT("HARPY")) OfferVoLine(TEXT("DEFEND"), Key);  // impersonal line: the card is still face down
}

void AS08FlowGameMode::AudioOnCombatEvent(const FS09CombatStageEvent& Event) {
  const FS09CombatStageInput& In = CombatStage.GetInput();
  const FS09CombatReveal& R = In.Reveal;
  switch (Event.Type) {
    case ES09CombatEvent::FlipAttack:
      PlayCueBank(TEXT("CUE-010"), TEXT("card.attack"), In.Seq, TEXT("CRD-FLIP"));
      if (!bAudioBoostDeclared && R.Boosts.Num() > 0 && AudioKeyOf(In.AttackerId) == TEXT("ARTHUR")) {
        PlayCueBank(TEXT("CUE-014"), In.AttackerId, In.Seq, TEXT("FX-ARTHUR-BOOST"));
      }
      bAudioBoostDeclared = false;
      break;
    case ES09CombatEvent::FlipDefense:
      PlayCueBank(TEXT("CUE-010"), TEXT("card.defense"), In.Seq,
                  R.bNoDefense ? TEXT("CMB-NO-DEFENSE") : TEXT("CRD-FLIP"));
      break;
    case ES09CombatEvent::Effect: {
      const bool bValueChange = In.Effects.IsValidIndex(Event.EffectIndex) &&
                                S09CombatEffectLog::IsValueChangeKind(In.Effects[Event.EffectIndex].Kind);
      PlayBankSfx(bValueChange ? TEXT("CRD-VALUE-CHANGE") : TEXT("CMB-EFFECT-LINE"), TEXT("SFX"), TEXT("effect"));
      break;
    }
    case ES09CombatEvent::Slam: {
      PlayCueBank(TEXT("CUE-010"), TEXT("slam"), In.Seq, TEXT("CMB-SLAM"));
      if (bAudioBoostFizzle) {  // the attack card was cancelled: its boost goes out without effect
        bAudioBoostFizzle = false;
        PlayBankSfx(TEXT("FX-ARTHUR-BOOST-FIZZLE"), TEXT("SFX"), TEXT("fizzle"));
      }
      // signature cards speak from the reveal on (public)
      if (R.bAttackKnown) {
        const FString AttackerKey = AudioKeyOf(In.AttackerId);
        if (const FSignatureCard* S = FindSignature(R.Attack.Name, AttackerKey); S && *S->Speaker) {
          OfferVoLine(S->Event, S08AudioBank::IsWaywardSister(AttackerKey) ? AttackerKey : S->Speaker);
        }
      }
      if (R.bDefenseKnown && !R.bNoDefense) {
        const FString DefenderKey = AudioKeyOf(In.TargetId);
        if (const FSignatureCard* S = FindSignature(R.Defense.Name, DefenderKey)) {
          if (*S->Speaker) OfferVoLine(S->Event, S08AudioBank::IsWaywardSister(DefenderKey) ? DefenderKey : S->Speaker);
          if (FCString::Strcmp(S->Fx, TEXT("FX-HISS")) == 0) PlayBankSfx(TEXT("FX-HISS"), TEXT("SFX"), TEXT("card"));
        }
      }
      const auto PresentAura = [this](int32 Bonus, const FString& FighterId) {
        if (Bonus <= 0) return;
        const FS08BoardFighter* Fighter = FindFighter(FighterId);
        if (!Fighter) return;
        if (BoardActor && Fighter->IsAlive()) BoardActor->PlayConfirmPulse(Fighter->X, Fighter->Y, false);
        OfferVoLine(TEXT("ABILITY"), HeroKeyOfOwner(Fighter->OwnerId));
      };
      PresentAura(In.AuraAttackBonus, In.AttackerId);
      PresentAura(In.AuraDefenseBonus, In.TargetId);
      break;
    }
    case ES09CombatEvent::Lunge: {
      if (CombatStage.LungePlayRate() <= 0.0f) break;  // speed "none": no lunge, no whoosh (02 §5.6)
      const FString Type = S08AudioBank::HitType(AudioKeyOf(In.AttackerId));
      PlayBankSfx(FString::Printf(TEXT("CMB-LUNGE-%s"), *Type), TEXT("SFX"), TEXT("lunge"));
      break;
    }
    case ES09CombatEvent::Block: {
      // damage 0 at the contact frame: the block, not the hit (02 §6 p. 3); Bewilderment blocks with an illusion
      const bool bIllusion = R.bDefenseKnown && R.Defense.Name.Equals(TEXT("Bewilderment"), ESearchCase::IgnoreCase);
      FS08SoundRequest Hit;
      Hit.Point = ES08SoundPoint::Hit;
      Hit.CueId = TEXT("CUE-011");
      Hit.Subject = In.TargetId;
      Hit.Seq = In.Seq;
      Hit.EventMs = NowMs();
      Hit.DueMs = Event.AtMs;
      Hit.BankId = bIllusion ? TEXT("CMB-BLOCK-ILLUSION") : TEXT("CMB-BLOCK-SHIELD");
      PlayCueSound(Hit);
      break;
    }
    case ES09CombatEvent::End: {
      if (In.Damage == 0 && AudioKeyOf(In.AttackerId) == TEXT("ANGEL")) {
        OfferVoLine(TEXT("ABILITY"), TEXT("ANGEL"));
      }
      TArray<FString> Lines;
      Music.CombatEnd(NowMs(), Lines);
      WriteCueLines(Lines);
      break;
    }
    default:
      break;
  }
}

void AS08FlowGameMode::AudioOnHit(const FString& FighterId, int32 Seq, int64 DueMs) {
  // the hit type of the attacker (02 §4.5); outside a staged combat: the effect / exhaustion hit
  const bool bStaged = CombatStage.IsActive() && CombatStage.GetInput().TargetId == FighterId;
  const FS09CombatStageInput& In = CombatStage.GetInput();
  int32 Damage = bStaged ? In.Damage : 0;
  const FS08BoardFighter* Target =
      Fighters.FindByPredicate([&FighterId](const FS08BoardFighter& E) { return E.Id == FighterId; });
  if (!bStaged && Target) {
    if (const int32* Last = AudioLastHp.Find(FighterId)) Damage = FMath::Max(0, *Last - Target->Health);
  }
  FString Bank = bStaged ? FString::Printf(TEXT("CMB-HIT-%s"), *S08AudioBank::HitType(AudioKeyOf(In.AttackerId)))
                         : TEXT("CMB-HIT-MAGIC");
  if (bStaged && In.Reveal.bAttackKnown && In.Reveal.Attack.Name.Equals(TEXT("Gaze of Stone"), ESearchCase::IgnoreCase) &&
      Damage >= 8) {
    Bank = TEXT("FX-PETRIFY");
  }
  FS08PendingHit Pending;
  Pending.Request.Point = ES08SoundPoint::Hit;
  Pending.Request.CueId = TEXT("CUE-011");
  Pending.Request.Subject = FighterId;
  Pending.Request.Seq = Seq;
  Pending.Request.EventMs = NowMs();
  Pending.Request.DueMs = DueMs;
  Pending.Request.BankId = Bank;
  Pending.Damage = Damage;
  Pending.bStaged = bStaged;
  PendingHits.Add(Pending);
  // layers: heavy (Excalibur / >= 5) and the lethal tail
  const bool bExcalibur = bStaged && In.Reveal.bAttackKnown && In.Reveal.Attack.Name.Equals(TEXT("Excalibur"),
                                                                                            ESearchCase::IgnoreCase);
  if (bExcalibur || Damage >= 5) PlayBankSfx(TEXT("CMB-HIT-HEAVY"), TEXT("SFX"), TEXT("layer"));
  if (bStaged && In.bLethal) PlayBankSfx(TEXT("CMB-HIT-LETHAL"), TEXT("SFX"), TEXT("layer"));
  // VO: hurt (wordless), a big hit for heroes; low HP once (final stand)
  int32 Harpy = 1;
  const FString Key = AudioKeyOf(FighterId, &Harpy);
  const bool bLethal = Target && (Target->Health <= 0 || Target->bDefeated);
  if (!bLethal) {
    if (Target && Target->bIsHero && Damage >= 4) {
      OfferVoLine(TEXT("HURT-BIG"), Key);
    } else {
      OfferVoLine(TEXT("HURT"), Key, false, Harpy);
    }
  }
  if (Target && Target->bIsHero && !bLethal && Target->MaxHealth > 0 && Target->Health * 4 <= Target->MaxHealth) {
    TArray<FString> Lines;
    Music.HeroHp(Target->Health, Target->MaxHealth, NowMs(), Lines);
    WriteCueLines(Lines);
    if (!AudioLowHpDone.Contains(FighterId)) {
      AudioLowHpDone.Add(FighterId);
      OfferVoLine(TEXT("LOW-HP"), Key);
      if (Key == TEXT("ARTHUR")) {
        DelaySoundVo(TEXT("ALLY-LOW"), TEXT("MERLIN"), 2600);  // Merlin answers, if alive (the director drops it if not)
      }
    }
  }
  if (Target) AudioLastHp.Add(FighterId, Target->Health);
}

void AS08FlowGameMode::DelaySoundVo(const FString& Event, const FString& Speaker, int32 InMs, bool bAnswer,
                                    const FString& OwnerId) {
  FS08DelayedSound D;
  D.DueMs = NowMs() + InMs;
  D.BankId = Event;
  D.SoundClass = TEXT("VO");
  D.Tag = Speaker;
  D.VoiceOwnerId = OwnerId;
  D.bAnswer = bAnswer;
  DelayedSounds.Add(D);
}

void AS08FlowGameMode::AudioOnDeath(const FString& FighterId, bool bHero, int32 Seq, int32 DissolveAtMs) {
  int32 Harpy = 1;
  const FString Key = AudioKeyOf(FighterId, &Harpy);
  const FS08BoardFighter* F =
      Fighters.FindByPredicate([&FighterId](const FS08BoardFighter& E) { return E.Id == FighterId; });
  const FString Bank = Key.IsEmpty() ? FString(TEXT("DTH-TEMPLATE")) : FString::Printf(TEXT("DTH-%s"), *Key);
  PlayCueBank(TEXT("CUE-013"), FighterId, Seq, S08AudioBank::Find(Bank) ? Bank : FString(TEXT("DTH-TEMPLATE")));
  DelaySound(FMath::Max(0, DissolveAtMs), TEXT("DTH-DISSOLVE"), TEXT("SFX"), TEXT("dissolve"));
  OfferVoLine(TEXT("DEATH"), Key, false, Harpy);
  TArray<FString> Lines;
  const bool bSister = F && S08AudioBank::IsWaywardSister(Key);
  const bool bTeamAlive = bSister && !S08AudioBank::LivingSisterVoices(Fighters, F->OwnerId).IsEmpty();
  if (bSister ? !bTeamAlive : bHero) {
    Music.HeroFallen(NowMs(), Lines);
  } else if (F) {
    // a sidekick: its hero grieves, the killer gloats, the music marks it (own: the hero's motif; enemy: an accent)
    const FString OwnerHero = HeroKeyOfOwner(F->OwnerId);
    if (!OwnerHero.IsEmpty()) DelaySoundVo(TEXT("ALLY-DOWN"), OwnerHero, 1400, false, F->OwnerId);
    Music.SidekickDown(F->OwnerId == ViewerIdNow() ? AudioOwnHeroKey : FString(), Seq, NowMs(), Lines);
    if (CombatStage.IsActive() && CombatStage.GetInput().TargetId == FighterId) {
      int32 KillerHarpy = 1;
      const FString Killer = AudioKeyOf(CombatStage.GetInput().AttackerId, &KillerHarpy);
      if (S08AudioBank::IsWaywardSister(Killer)) {
        if (const FS08BoardFighter* Actor = FindFighter(CombatStage.GetInput().AttackerId)) {
          DelaySoundVo(TEXT("ENEMY-DOWN"), Killer, 2600, false, Actor->OwnerId);
        }
      } else {
        DelaySoundVo(TEXT("ENEMY-DOWN"), Killer, 2600);
      }
    }
  }
  WriteCueLines(Lines);
}

void AS08FlowGameMode::AudioOnCardSlot(const FS09SlotCard& Card) {
  const int32 Seq = Card.Seq;
  if (Card.Ribbon == ES09SlotRibbon::Discarded) {
    PlayBankSfx(TEXT("CRD-DISCARD"), TEXT("SFX"), TEXT("discard"));
    return;
  }
  if (Card.Ribbon == ES09SlotRibbon::Boosted) {
    PlayBankSfx(TEXT("CRD-BOOST-REVEAL"), TEXT("SFX"), TEXT("boost"));
    if (HeroKeyOfOwner(Card.OwnerId) == TEXT("HARRYHOUDINI")) OfferVoLine(TEXT("ABILITY"), TEXT("HARRYHOUDINI"));
    return;
  }
  // a scheme (CUE-006): the seal and page for everyone; the signature effect and line (Prophecy: the owner only)
  PlayCueBank(TEXT("CUE-006"), Card.OwnerId, Seq, TEXT("CRD-SCHEME"));
  const FString HeroKey = HeroKeyOfOwner(Card.OwnerId);
  if (HeroKey == TEXT("LOKI") && Card.Card.Name.StartsWith(TEXT("Trick:"), ESearchCase::IgnoreCase)) {
    OfferVoLine(TEXT("ABILITY"), HeroKey);
    return;
  }
  if (const FSignatureCard* S = FindSignature(Card.Card.Name, HeroKey)) {
    const bool bPrivate = FCString::Strcmp(S->Name, TEXT("Prophecy")) == 0;
    if (*S->Fx && (!bPrivate || !Card.bOpponent)) DelaySound(450, S->Fx, TEXT("SFX"), TEXT("scheme"));
    if (*S->Speaker) OfferTeamVoLine(S->Event, S->Speaker, Card.OwnerId);
    if (FCString::Strcmp(S->Name, TEXT("Winged Frenzy")) == 0) DelaySoundVo(TEXT("FRENZY"), TEXT("HARPY"), 900);
  } else {
    OfferTeamVoLine(TEXT("SCHEME"), HeroKey, Card.OwnerId);
  }
}

void AS08FlowGameMode::AudioOnTurn(bool bOwnTurn) {
  if (!bOwnTurn) return;
  AudioLastInputMs = NowMs();
  bIdleOffered = false;
  const FString TurnKey = HeroKeyOfOwner(ViewerIdNow());
  const FString ActiveKey = TurnKey.IsEmpty() ? AudioOwnHeroKey : TurnKey;
  if (AudioOwnTurns++ > 0) {
    if (ActiveKey == TEXT("BLOODYMARY") && Hud.ActionsRemaining >= 3) {
      OfferTeamVoLine(TEXT("ABILITY"), ActiveKey, ViewerIdNow());
    } else {
      OfferTeamVoLine(TEXT("TURN-START"), ActiveKey, ViewerIdNow());
    }
  }
}

FString AS08FlowGameMode::AudioOnResult() {
  TArray<FString> Lines;
  // AUD-P2-17: map mutual-destruction draw to ES08MatchOutcome::Draw (never STG-LOSE).
  const ES08MatchOutcome Outcome = Hud.bDraw          ? ES08MatchOutcome::Draw
                                   : !Hud.bWinnerKnown ? ES08MatchOutcome::Aborted
                                   : Hud.bViewerWon    ? ES08MatchOutcome::Win
                                                       : ES08MatchOutcome::Lose;
  const FString Sting = Music.Result(Outcome, AudioOwnHeroKey, NowMs(), Lines);
  WriteCueLines(Lines);
  for (const TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
    if (Bed) Bed->FadeOut(2.0f, 0.0f);
  }
  Ambience.Stop();
  if (Outcome == ES08MatchOutcome::Win || Outcome == ES08MatchOutcome::Lose) {
    const FString ActiveKey = HeroKeyOfOwner(ViewerIdNow());
    DelaySoundVo(Outcome == ES08MatchOutcome::Win ? TEXT("VICTORY") : TEXT("DEFEAT"),
                 ActiveKey.IsEmpty() ? AudioOwnHeroKey : ActiveKey, 3900, false, ViewerIdNow());
  }
  if (bAudioRecording) AudioRecordStopMs = NowMs() + 8000;  // the sting, the theme and the last line are in
  return Sting;
}

void AS08FlowGameMode::NoteAudioInput() { AudioLastInputMs = NowMs(); }

// ---------------------------------------------------------------- AU-S5

void AS08FlowGameMode::AudioOnStage(ES08Stage OldStage, ES08Stage NewStage) {
  TArray<FString> Lines;
  if (OldStage == ES08Stage::Room && NewStage != ES08Stage::Room) {
    DelayedSounds.RemoveAll([](const FS08DelayedSound& D) { return D.SoundClass == TEXT("VO") && D.BankId == TEXT("SELECT"); });
  }
  if (OldStage == ES08Stage::Started && NewStage != ES08Stage::Started) {
    StopAudioRecording(TEXT("leave"));
    StopMatchVoice(TEXT("leave"));
    // AUD-P1-21 / AUD-P1-22: stop & destroy map ambience beds on leaving a match and evict per-match audio assets.
    for (TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
      DestroyAudioComp(Bed);
    }
    AmbBeds.Reset();
    Ambience.Stop();
    for (auto It = CueSoundAssets.CreateIterator(); It; ++It) {
      if (IsPerMatchAudioAssetPath(It.Key())) It.RemoveCurrent();
    }
  }
  // the match begins: the host's countdown screen (SC-18) plays UI-ROOM-COUNT-GO itself at its end; the guest has no
  // countdown - the start sounds here unless the screen played it just before
  if (OldStage == ES08Stage::Room && NewStage == ES08Stage::Started && Flow.IsValid() && !Flow->GetRoom().bResuming &&
      NowMs() - AudioRoomCountGoMs > 8000) {
    PlayBankSfx(TEXT("UI-ROOM-COUNT-GO"), TEXT("UI"), TEXT("room"));
  }
  // the menu theme outside the match from the end of BOOT on (visual SC-03): the login and the lobby full, the room
  // quiet (no drums) while the players get ready
  if (!bBench && (NewStage == ES08Stage::Login || NewStage == ES08Stage::Lobby || NewStage == ES08Stage::Room) &&
      OldStage != NewStage) {
    Music.Menu(NowMs(), NewStage == ES08Stage::Room, Lines);
  }
  if (OldStage == ES08Stage::Login || OldStage == ES08Stage::Boot) {
    // an automated client goes straight to its room: any stage after the sign-in is its success
    if (NewStage == ES08Stage::Lobby || NewStage == ES08Stage::Room || NewStage == ES08Stage::Started) {
      PlayBankSfx(TEXT("UI-LOGIN-OK"), TEXT("UI"), TEXT("login"));
    }
    if (NewStage == ES08Stage::Failed) PlayBankSfx(TEXT("UI-LOGIN-ERR"), TEXT("UI"), TEXT("login"));
  }
  WriteCueLines(Lines);
}

void AS08FlowGameMode::StopMatchVoice(const TCHAR* Reason) {
  // the match is left (the result screen -> the lobby): its line, its subtitle and its queued sounds end with it
  const int64 Now = NowMs();
  const int32 Dropped = DelayedSounds.Num();
  DelayedSounds.Reset();
  PendingHits.Reset();
  const bool bWasPlaying = bVoPlaying;
  DestroyAudioComp(VoAudio);
  if (bVoPlaying) {
    bVoPlaying = false;
    Vo.Finished(Now);
    Music.SetVoActive(false, Now);
  }
  if (SubtitleBox.IsValid()) SubtitleBox->SetVisibility(EVisibility::Collapsed);
  UmHudHideSubtitle();  // VS-4 HB-41
  SubtitleUntilMs = 0;
  FS08Trace::Write(FString::Printf(TEXT("VO stop reason=%s playing=%d dropped=%d t=%lld"), Reason, bWasPlaying ? 1 : 0,
                                   Dropped, static_cast<long long>(Now)));
}

void AS08FlowGameMode::ResetAudioMatch() {
  bAudioMatchStarted = false;
  AudioMatchGameId.Reset();
  AudioOwnTurns = 0;
  AudioOwnHand = -1;
  AudioOppHand = -1;
  AudioOwnDeck = -1;
  AudioOppDeck = -1;
  AudioLastHp.Reset();
  AudioLowHpDone.Reset();
  bIdleOffered = false;
  AudioIdleCount = 0;
  bAudioDiscardDraft = false;
  AudioHandLimitMs = MIN_int64 / 2;
  PendingHits.Reset();
  DelayedSounds.Reset();
  DeadlineBeeper.Reset();
  AudioGazeHeadId.Reset();
  bAudioGazeRequestDue = false;
  AudioDraftManeuverId.Reset();
  AudioPushBySeq.Reset();
  bAudioBoostDeclared = false;
  bAudioBoostFizzle = false;
  AudioPlaceSteps.Reset();
  AudioBoostCardId.Reset();
  bAudioStreamSeenReady = false;
  bAudioNetLost = false;
  AudioStreamDownSinceMs = -1;
}

void AS08FlowGameMode::AudioOnPendingOpen(const FString& HeadId) {
  if (AudioOwnHeroKey == TEXT("DRJILLTRENT") && HeadId.StartsWith(TEXT("jill-gadget:"))) {
    OfferVoLine(TEXT("ABILITY"), AudioOwnHeroKey);
    return;
  }
  if (AudioOwnHeroKey == TEXT("CHUPACABRA") && HeadId.StartsWith(TEXT("ability-chupacabra-draw-"))) {
    OfferVoLine(TEXT("ABILITY"), AudioOwnHeroKey);
    return;
  }
  if (AudioOwnHeroKey == TEXT("LOKI") && HeadId.StartsWith(TEXT("loki-return:"))) {
    OfferVoLine(TEXT("CARD-RECOVERY"), AudioOwnHeroKey);
    return;
  }
  // the presenter's Observe already gates the reopen of one head (the server reuses the id every turn)
  if (!S08AudioCues::IsMedusaGazeHead(HeadId)) return;
  AudioGazeHeadId = HeadId;
  bAudioGazeRequestDue = true;
}

void AS08FlowGameMode::AudioOnPendingAnswered(const FString& HeadId, const FString& FighterId, bool bUsed,
                                              const FString& Type) {
  // a card made this player discard (DISCARD_CARDS): the cards leave the hand with the forced-discard sweep
  if (bUsed && Type == TEXT("DISCARD_CARDS")) PlayBankSfx(TEXT("CRD-FORCED-DISCARD"), TEXT("SFX"), TEXT("discard"));
  if (bUsed && HeadId.StartsWith(TEXT("genie-wish:"))) OfferVoLine(TEXT("ABILITY"), TEXT("THEGENIE"));
  if (bUsed && HeadId.StartsWith(TEXT("yennenga-damage:"))) OfferVoLine(TEXT("ABILITY"), TEXT("YENNENGA"));
  if (bUsed && HeadId.StartsWith(TEXT("ability-robin-hood-move-"))) OfferVoLine(TEXT("ABILITY"), TEXT("ROBINHOOD"));
  if (bUsed && HeadId.StartsWith(TEXT("ability-bruce-lee-move-"))) OfferVoLine(TEXT("ABILITY"), TEXT("BRUCELEE"));
  if (bUsed && AudioOwnHeroKey == TEXT("SHERLOCKHOLMES") &&
      (Type == TEXT("CARD_VALUE_CHOICE") || Type == TEXT("REVEALED_CARD_CHOICE") ||
       (Type == TEXT("CHOOSE_ONE") &&
        (CommandUi.PendingChoice.Mode.Equals(TEXT("NUMBER"), ESearchCase::IgnoreCase) ||
         HeadId.Contains(TEXT("sherlock"), ESearchCase::IgnoreCase))))) {
    OfferVoLine(TEXT("ABILITY"), TEXT("SHERLOCKHOLMES"));
  }
  if (!S08AudioCues::IsMedusaGazeHead(HeadId)) return;
  bAudioGazeRequestDue = false;
  AudioGazeHeadId.Reset();
  if (bUsed) {
    PlayCueBank(TEXT("CUE-014"), FighterId.IsEmpty() ? HeadId : FighterId,
                Flow.IsValid() ? Flow->GetAppliedSnapshot().SequenceNumber : -1, TEXT("FX-GAZE-BEAM"));
  } else {
    PlayBankSfx(TEXT("FX-GAZE-DECLINE"), TEXT("SFX"), TEXT("gaze"));
  }
}

void AS08FlowGameMode::AudioOnDraftOpen(const FString& ManeuverId, int32 Movable) {
  if (Movable < 2 || ManeuverId.IsEmpty() || ManeuverId == AudioDraftManeuverId) return;
  AudioDraftManeuverId = ManeuverId;
  PlayBankSfx(TEXT("BRD-CANDIDATES"), TEXT("SFX"), TEXT("candidates"));
  if (AudioOwnHeroKey == TEXT("SINBAD") && AudioOwnTurns > 1) OfferVoLine(TEXT("ABILITY"), TEXT("SINBAD"));
  if (AudioOwnHeroKey == TEXT("BIGFOOT") && AudioOwnTurns > 1) OfferVoLine(TEXT("ABILITY"), TEXT("BIGFOOT"));
}

void AS08FlowGameMode::AudioOnEffectTrail(int32 Seq, const TArray<FString>& Pushed) {
  if (!Pushed.Num()) return;
  AudioPushBySeq.Add(Seq, Pushed);
  for (auto It = AudioPushBySeq.CreateIterator(); It; ++It) {
    if (It.Key() < Seq - 16) It.RemoveCurrent();  // a held scheme releases its moves a few seqs later at most
  }
}

void AS08FlowGameMode::AudioTickDeadline() {
  if (CommandUi.Mode != ES09CommandMode::CombatDefense || !CommandUi.Combat.bHasTimeoutAt) return;
  const FString Bank =
      DeadlineBeeper.Feed(CommandUi.Combat.TimeoutAt.ToIso8601(), CommandUi.Combat.SecondsUntilDeadline());
  if (!Bank.IsEmpty()) PlayBankSfx(Bank, TEXT("UI"), TEXT("timer"));
}

void AS08FlowGameMode::StartAudioRecording() {
#if !UE_BUILD_SHIPPING
  if (AudioRecordFile.IsEmpty() || bAudioRecording) return;
  Audio::FMixerDevice* Mixer = FAudioDeviceManager::GetAudioMixerDeviceFromWorldContext(this);
  if (!Mixer) {
    FS08Trace::Write(TEXT("AUDIO-REC unavailable (no audio mixer device)"));
    return;
  }
  // An automated client runs unfocused, and the engine mutes an unfocused app before the mix
  // (UnfocusedVolumeMultiplier=0): the recording would be silence. The recording client keeps its volume and silences
  // its speakers at the main submix's output gain instead - the submix records its buffer before that gain.
  AudioRecordPrevUnfocused = FApp::GetUnfocusedVolumeMultiplier();
  FApp::SetUnfocusedVolumeMultiplier(1.0f);
  FApp::SetVolumeMultiplier(1.0f);
  Mixer->SetSubmixOutputVolume(&Mixer->GetMainSubmixObject(), 0.0f);
  Mixer->StartRecording(nullptr, 900.0f);  // the main submix: everything this client plays, after the master volume
  bAudioRecording = true;
  AudioRecordStopMs = -1;
  FS08Trace::Write(FString::Printf(TEXT("AUDIO-REC start t=%lld file=%s master=%.2f"), static_cast<long long>(NowMs()),
                                   *AudioRecordFile, CueSound.GetAudio().MasterGain()));
#endif  // !UE_BUILD_SHIPPING
}

void AS08FlowGameMode::StopAudioRecording(const TCHAR* Why) {
#if !UE_BUILD_SHIPPING
  if (!bAudioRecording) return;
  bAudioRecording = false;
  AudioRecordStopMs = -1;
  Audio::FMixerDevice* Mixer = FAudioDeviceManager::GetAudioMixerDeviceFromWorldContext(this);
  if (!Mixer) return;
  float Channels = 0.0f;
  float Rate = 0.0f;
  Audio::FAlignedFloatBuffer& Recorded = Mixer->StopRecording(nullptr, Channels, Rate);
  Mixer->SetSubmixOutputVolume(&Mixer->GetMainSubmixObject(), 1.0f);
  FApp::SetUnfocusedVolumeMultiplier(AudioRecordPrevUnfocused);
  if (Recorded.Num() == 0 || Channels < 1.0f || Rate <= 0.0f) {
    FS08Trace::Write(FString::Printf(TEXT("AUDIO-REC stop why=%s ok=0 (no data)"), Why));
    return;
  }
  const double Seconds = Recorded.Num() / (static_cast<double>(Channels) * Rate);
  // written now, on the game thread: an automated client may exit right after the match
  Audio::TSampleBuffer<int16> Samples(Recorded, FMath::RoundToInt(Channels), FMath::RoundToInt(Rate));
  Audio::FSoundWavePCMWriter Writer;
  FString Written;
  const bool bOk = Writer.SynchronouslyWriteToWavFile(Samples, FPaths::GetBaseFilename(AudioRecordFile),
                                                      FPaths::GetPath(AudioRecordFile), &Written);
  FS08Trace::Write(FString::Printf(
      TEXT("AUDIO-REC stop why=%s ok=%d t=%lld seconds=%.1f channels=%d rate=%d master=%.2f file=%s"), Why, bOk ? 1 : 0,
      static_cast<long long>(NowMs()), Seconds, FMath::RoundToInt(Channels), FMath::RoundToInt(Rate),
      CueSound.GetAudio().MasterGain(), Written.IsEmpty() ? *AudioRecordFile : *Written));
#else
  (void)Why;
#endif  // !UE_BUILD_SHIPPING
}

namespace {
// AU-S5 (07 §9): the make-up gain of the mix bus. A recorded match at the default volumes measured -24.9..-25.7 LUFS-I
// without it (target -20 ±2); FS08PeakLimiter keeps every sample under -1.5 dBFS.
constexpr float GS08MixMakeupDb = 5.0f;
}  // namespace

void AS08FlowGameMode::InstallMasterLimiter() {
  if (MasterLimiter) return;
#if !UE_BUILD_SHIPPING
  if (FParse::Param(FCommandLine::Get(), TEXT("S08MixLegacy"))) {
    ArtHud.PendingTrace.Add(TEXT("AUDIO-MIX legacy (no limiter, no make-up)"));
    return;
  }
#endif
  FS08MixLimiterSettings Settings;
  Settings.MakeupDb = GS08MixMakeupDb;
#if !UE_BUILD_SHIPPING
  FParse::Value(FCommandLine::Get(), TEXT("S08MixMakeupDb="), Settings.MakeupDb);
#endif
  Settings.MakeupDb = FMath::Clamp(Settings.MakeupDb, -12.0f, 12.0f);
  Settings.CeilingDb = -1.5f;  // the sample ceiling; the true peak stays <= -1 dBTP
  US08MixLimiterPreset* Preset = NewObject<US08MixLimiterPreset>(this);
  Preset->Settings = Settings;
  Preset->SetSettings(Settings);
  UAudioMixerBlueprintLibrary::AddMasterSubmixEffect(this, Preset);
  Preset->SetSettings(Settings);  // the registered instance picks the settings up on the next audio block as well
  MasterLimiter = Preset;
  ArtHud.PendingTrace.Add(FString::Printf(TEXT("AUDIO-MIX limiter ceiling=%.1f lookahead=%.0f makeup=%.1f"),
                                          Settings.CeilingDb, Settings.LookaheadMs, Settings.MakeupDb));
}

void AS08FlowGameMode::RemoveMasterLimiter() {
  if (!MasterLimiter) return;
  UAudioMixerBlueprintLibrary::RemoveMasterSubmixEffect(this, MasterLimiter);
  MasterLimiter = nullptr;
}

void AS08FlowGameMode::AudioOnRoom(const FS08RoomState& Room) {
  const FString Viewer = Flow.IsValid() ? Flow->GetUserId() : FString();
  for (const FString& Bank : S08AudioCues::RoomSounds(AudioRoom, Room, Viewer)) PlayBankSfx(Bank, TEXT("UI"), TEXT("room"));
  AudioRoom = Room;
}

void AS08FlowGameMode::AudioOnRevive(const FString& FighterId) {
  const FString Key = AudioKeyOf(FighterId);
  if (Key == TEXT("HARPY")) PlayBankSfx(TEXT("FX-HARPY-RETURN"), TEXT("SFX"), TEXT("revive"));
  else if (Key == TEXT("SUNWUKONGCLONE")) OfferVoLine(TEXT("ABILITY"), TEXT("SUNWUKONG"));
  else if (Key == TEXT("YENNENGAARCHER")) OfferVoLine(TEXT("ABILITY"), TEXT("YENNENGA"));
}

void AS08FlowGameMode::AudioOnSkippedEffect() {
  if (AudioNoTargetFrame == GFrameCounter) return;
  AudioNoTargetFrame = GFrameCounter;
  PlayBankSfx(TEXT("FX-NO-TARGET"), TEXT("SFX"), TEXT("no-target"));
}

void AS08FlowGameMode::AudioNotePlace(const FString& FighterId, int32 Seq) {
  AudioPlaceSteps.Add(FString::Printf(TEXT("%s|%d"), *FighterId, Seq));
}

void AS08FlowGameMode::TickAudioWatchers() {
  // panels: the deck lists (K / Shift+K) and the discard browser (D)
  const bool bDeck = DeckPanel.IsOpen();
  if (bDeck != bAudioDeckPanelOpen) PlayBankSfx(bDeck ? TEXT("UI-PANEL-OPEN") : TEXT("UI-PANEL-CLOSE"), TEXT("UI"), TEXT("panel"));
  bAudioDeckPanelOpen = bDeck;
  if (bDiscardBrowserOpen != bAudioDiscardOpen) {
    PlayBankSfx(bDiscardBrowserOpen ? TEXT("UI-PANEL-OPEN") : TEXT("UI-PANEL-CLOSE"), TEXT("UI"), TEXT("panel"));
  }
  bAudioDiscardOpen = bDiscardBrowserOpen;
  // the card inspector: open, then a page per other card
  if (bInspecting && !bAudioInspecting) {
    PlayBankSfx(TEXT("CRD-INSPECT-OPEN"), TEXT("SFX"), TEXT("inspect"));
  } else if (bInspecting && InspectedCard.InstanceId != AudioInspectedId) {
    PlayBankSfx(TEXT("CRD-INSPECT-PAGE"), TEXT("SFX"), TEXT("inspect"));
  }
  bAudioInspecting = bInspecting;
  AudioInspectedId = bInspecting ? InspectedCard.InstanceId : FString();
  // the boost slot of an open maneuver draft: a card put in by the player (a snapshot re-baselines it silently)
  if (CommandUi.Mode == ES09CommandMode::ManeuverDraft && !CommandUi.BoostCardId.IsEmpty() &&
      CommandUi.BoostCardId != AudioBoostCardId) {
    PlayBankSfx(TEXT("CRD-BOOST-PLACE"), TEXT("SFX"), TEXT("boost"));
  }
  AudioBoostCardId = CommandUi.BoostCardId;
  // the live stream of the match (the reconnect banner keys off the same state): lost for 1.5 s / back
  if (Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && bAudioMatchStarted && !bBench) {
    const int64 Now = NowMs();
    const bool bReady = Flow->IsStreamReady();
    if (bReady) {
      bAudioStreamSeenReady = true;
      AudioStreamDownSinceMs = -1;
      if (bAudioNetLost) {
        bAudioNetLost = false;
        TArray<FString> Lines;
        Music.SetDisconnected(false, Now, Lines);
        WriteCueLines(Lines);
        PlayCueBank(TEXT("CUE-018"), TEXT("net"), Hud.SequenceNumber, FString());
      }
    } else if (bAudioStreamSeenReady && !bAudioNetLost) {
      if (AudioStreamDownSinceMs < 0) AudioStreamDownSinceMs = Now;
      if (Now - AudioStreamDownSinceMs >= 1500) {
        bAudioNetLost = true;
        TArray<FString> Lines;
        Music.SetDisconnected(true, Now, Lines);
        WriteCueLines(Lines);
        PlayCueBank(TEXT("CUE-017"), TEXT("net"), Hud.SequenceNumber, FString());
      }
    }
  }
}

void AS08FlowGameMode::PlayScreenSound(FName BankId) {
  const FString Id = BankId.ToString();
  if (!S08AudioBank::Find(Id)) {
    FS08Trace::Write(FString::Printf(TEXT("AUDIO-SCREEN unknown bank=%s"), *Id));
    return;
  }
  if (Id == TEXT("UI-ROOM-COUNT-GO")) AudioRoomCountGoMs = NowMs();  // the stage change does not repeat it
  PlayBankSfx(Id, Id.StartsWith(TEXT("STG-")) ? TEXT("Music") : TEXT("UI"), TEXT("screen"));
}

void AS08FlowGameMode::SetAudioPaused(bool bPaused) {
  Music.SetPaused(bPaused, NowMs());
  FS08Trace::Write(FString::Printf(TEXT("MUSIC pause=%d t=%lld"), bPaused ? 1 : 0, static_cast<long long>(NowMs())));
}

void AS08FlowGameMode::PlayHeroSelectSting(const FString& HeroName) {
  const FString Key = S08AudioBank::CharacterKey(HeroName);
  const FString Bank = FString::Printf(TEXT("STG-SELECT-%s"), *Key);
  if (S08AudioBank::Find(Bank)) PlayBankSfx(Bank, TEXT("Music"), TEXT("select"));
  DelayedSounds.RemoveAll([](const FS08DelayedSound& D) { return D.SoundClass == TEXT("VO") && D.BankId == TEXT("SELECT"); });
  const int32 VoiceDelayMs = S08AudioCues::HeroSelectVoiceDelayMs(Key);
  if (VoiceDelayMs != INDEX_NONE) DelaySoundVo(TEXT("SELECT"), Key, VoiceDelayMs);
}
