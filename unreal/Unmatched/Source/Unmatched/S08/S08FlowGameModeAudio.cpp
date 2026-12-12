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
#if WITH_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#endif

#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "Internationalization/Culture.h"
#include "Internationalization/Internationalization.h"
#include "Kismet/GameplayStatics.h"
#include "S08BoardActor.h"
#include "S08FlowGameMode.h"
#include "S08IconMotion.h"
#include "S08LiveTune.h"
#include "S08TraceLog.h"
#include "S08Weather.h"
#include "Sound/SoundBase.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Text/STextBlock.h"

namespace {
bool IsHuntsmanReply(const FS08DelayedSound& D) {
  return D.SoundClass == TEXT("VO") && D.Tag == TEXT("HUNTSMAN") && D.BankId == TEXT("REPLY");
}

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
  if (Key == TEXT("HUNTSMAN")) return bRu ? TEXT("Охотник") : TEXT("Huntsman");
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
  const TCHAR* RequiredLine = TEXT("");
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
      {TEXT("What's That In My Basket?"), TEXT("LITTLERED"), TEXT("CARD-BASKET"), TEXT("FX-LITTLERED-CARD-BASKET"), true, nullptr, true},
      {TEXT("Into the Woods"), TEXT("LITTLERED"), TEXT("CARD-BASKET"), TEXT("FX-LITTLERED-CARD-BASKET"), true, nullptr, true},
      {TEXT("Never Leave the Path"), TEXT("LITTLERED"), TEXT("CARD-BASKET"), TEXT("FX-LITTLERED-CARD-BASKET"), true, nullptr, true},
      {TEXT("What Big Eyes You Have"), TEXT("LITTLERED"), TEXT("CARD-EYES"), TEXT("FX-LITTLERED-CARD-EYES"), true, nullptr, true},
      {TEXT("What Big Ears You Have"), TEXT("LITTLERED"), TEXT("CARD-EYES"), TEXT("FX-LITTLERED-CARD-EYES"), true, nullptr, true},
      // Schemes are looked up by the owner hero. Combat cards use the revealed fighter.
      {TEXT("A Grimm Tale"), TEXT("HUNTSMAN"), TEXT("CARD-TALE"), TEXT(""), true, TEXT("LITTLERED"), true},
      {TEXT("Long Have I Sought You"), TEXT("HUNTSMAN"), TEXT("CARD-TRAIL"), TEXT(""), true, nullptr, true},
      {TEXT("The Wolf's Skin"), TEXT("HUNTSMAN"), TEXT("CARD-PELT"), TEXT(""), true, nullptr, true},
      {TEXT("The Wolf's Skin"), TEXT("LITTLERED"), TEXT("CARD-EYES"), TEXT("FX-LITTLERED-CARD-EYES"), true, nullptr, true},
      {TEXT("A Hunter's Eye"), TEXT("ROBINHOOD"), TEXT("CARD-HUNTER"), TEXT(""), true},
      {TEXT("Piercing Shot"), TEXT("ROBINHOOD"), TEXT("CARD-HUNTER"), TEXT(""), true},
      {TEXT("Disarming Shot"), TEXT("ROBINHOOD"), TEXT("CARD-HUNTER"), TEXT(""), true},
      {TEXT("Steal From the Rich"), TEXT("ROBINHOOD"), TEXT("CARD-STEAL"), TEXT(""), true},
      {TEXT("Defenders of Sherwood"), TEXT("ROBINHOOD"), TEXT("CARD-STEAL"), TEXT(""), true, TEXT("LITTLEJOHN")},
      // Card names in the English script share voice banks. Narrow the choice
      // after the reveal, keeping their normal offer probability and cooldown.
      {TEXT("Jeet Kune Do: Intercepting Fist"), TEXT("BRUCELEE"), TEXT("CARD-JKD"), TEXT("FX-BRUCELEE-JKD"),
       true, nullptr, false, TEXT("BRUCELEE-CARD-JKD-01")},
      {TEXT("Jeet Kune Do:"), TEXT("BRUCELEE"), TEXT("CARD-JKD"), TEXT("FX-BRUCELEE-JKD"),
       true, nullptr, true, TEXT("BRUCELEE-CARD-JKD-02")},
      {TEXT("Be Like Water"), TEXT("BRUCELEE"), TEXT("CARD-WATER"), TEXT("FX-BRUCELEE-WATER"),
       true, nullptr, false, TEXT("BRUCELEE-CARD-WATER-01")},
      {TEXT("One-Inch Punch"), TEXT("BRUCELEE"), TEXT("CARD-WATER"), TEXT("FX-BRUCELEE-INCH"),
       true, nullptr, false, TEXT("BRUCELEE-CARD-WATER-02")},
      {TEXT("Little Dragon"), TEXT("BRUCELEE"), TEXT("ABILITY"), TEXT(""), true},
      {TEXT("Bring It On"), TEXT("BRUCELEE"), TEXT("SCHEME"), TEXT(""),
       true, nullptr, false, TEXT("BRUCELEE-SCHEME-01")},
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
      {TEXT("Strength of the pack"), TEXT("ANCIENTLESHEN"), TEXT("CARD-PACK"), TEXT("DIO-WOLF-HOWL"), true},
      {TEXT("Disturbing howls"), TEXT("ANCIENTLESHEN"), TEXT("CARD-PACK"), TEXT("DIO-WOLF-HOWL"), true, TEXT("WOLF")},
      {TEXT("Vanish into murder"), TEXT("ANCIENTLESHEN"), TEXT("CARD-MURDER"), TEXT("FX-LESHEN-CROWS"), true},
      {TEXT("Flock of birds"), TEXT("ANCIENTLESHEN"), TEXT("CARD-MURDER"), TEXT("FX-LESHEN-CROWS"), true},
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
}  // namespace

#if WITH_AUTOMATION_TESTS
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BruceLeeCardsTest, "Unmatched.S08.Audio.BruceLee.Cards",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08BruceLeeCardsTest::RunTest(const FString&) {
  const auto Check = [this](const TCHAR* Name, const TCHAR* Voice, const TCHAR* Effect, const TCHAR* Take) {
    const FSignatureCard* Sig = FindSignature(Name, TEXT("BRUCELEE"));
    if (!TestTrue(Name, Sig && FString(Sig->Event) == Voice && FString(Sig->Fx) == Effect &&
                        (!*Effect || S08AudioBank::Find(Effect)) &&
                        S08AudioBank::Find(FString(TEXT("VO-BRUCELEE-")) + Voice))) return;
    TestNull(TEXT("another fighter"), FindSignature(Name, TEXT("ARTHUR")));
    FS08VoOffer Offer;
    Offer.Speaker = Sig->Speaker;
    Offer.Event = Sig->Event;
    Offer.RequiredLine = Sig->RequiredLine;
    TestEqual(Name, Offer.RequiredLine, FString(Take));
    if (!*Take) return;
    int32 Played = 0;
    for (int32 Seed = 1; Seed <= 48; ++Seed) {
      FS08VoDirector Director(Seed);
      TArray<FString> Trace;
      const FS08VoDecision Decision = Director.Offer(Offer, Trace);
      if (!Decision.bPlay) {
        TestEqual(Name, Decision.Reason, FString(TEXT("chance")));
        continue;
      }
      ++Played;
      TestEqual(Name, Decision.LineId, FString(Take));
      TestTrue(Name, !Decision.En.IsEmpty() && !Decision.Ru.IsEmpty());
      TestEqual(Name, Director.Offer(Offer, Trace).Reason, FString(TEXT("cooldown")));
    }
    TestTrue(Name, Played > 0 && Played < 48);
  };
  Check(TEXT("Be Like Water"), TEXT("CARD-WATER"), TEXT("FX-BRUCELEE-WATER"), TEXT("BRUCELEE-CARD-WATER-01"));
  Check(TEXT("One-Inch Punch"), TEXT("CARD-WATER"), TEXT("FX-BRUCELEE-INCH"), TEXT("BRUCELEE-CARD-WATER-02"));
  Check(TEXT("Jeet Kune Do: Intercepting Fist"), TEXT("CARD-JKD"), TEXT("FX-BRUCELEE-JKD"), TEXT("BRUCELEE-CARD-JKD-01"));
  for (const TCHAR* Form : {TEXT("High Straight Lead"), TEXT("Downward Side Kick"), TEXT("Short Lead Hook"),
                            TEXT("Corkscrew Finger Jab"), TEXT("Wrist Lock")}) {
    Check(*(FString(TEXT("Jeet Kune Do: ")) + Form), TEXT("CARD-JKD"), TEXT("FX-BRUCELEE-JKD"), TEXT("BRUCELEE-CARD-JKD-02"));
  }
  Check(TEXT("Little Dragon"), TEXT("ABILITY"), TEXT(""), TEXT(""));
  Check(TEXT("Bring It On"), TEXT("SCHEME"), TEXT(""), TEXT("BRUCELEE-SCHEME-01"));
  TestNull(TEXT("an unrevealed card cannot trigger a bank"), FindSignature(TEXT(""), TEXT("BRUCELEE")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08LittleRedCardAudioTest, "Unmatched.S08.Audio.LittleRedCards",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08LittleRedCardAudioTest::RunTest(const FString&) {
  for (const FString& Card : TArray<FString>{TEXT("What's That In My Basket?"), TEXT("Into the Woods"),
      TEXT("Never Leave the Path"), TEXT("What Big Eyes You Have"), TEXT("What Big Ears You Have"), TEXT("The Wolf's Skin")}) {
    const FSignatureCard* S = FindSignature(Card, TEXT("LITTLERED"));
    if (!TestNotNull(Card, S)) return false;
    const FString Fx = FString(TEXT("FX-LITTLERED-")) + S->Event;
    TestEqual(Card + TEXT(" sound and VO event"), FString(S->Fx), Fx);
    TestTrue(Card + TEXT(" registered"), S08AudioBank::Find(Fx) != nullptr &&
             S08AudioCues::HasVoBankAsset(TEXT("LITTLERED"), S->Event));
    TestNull(Card + TEXT(" other roster"), FindSignature(Card, TEXT("ARTHUR")));
  }
  TestNull(TEXT("unknown face-down card"), FindSignature(TEXT(""), TEXT("LITTLERED")));
  const FSignatureCard* Partner = FindSignature(TEXT("The Wolf's Skin"), TEXT("HUNTSMAN"));
  TestTrue(TEXT("partner keeps his own cue"), Partner && !*Partner->Fx && FString(Partner->Speaker) == TEXT("HUNTSMAN"));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08HuntsmanCardVoTest, "Unmatched.S08.Audio.HuntsmanCards",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08HuntsmanCardVoTest::RunTest(const FString&) {
  const auto Check = [this](const TCHAR* Name, const TCHAR* Fighter, const TCHAR* Speaker, const TCHAR* Event) {
    const FSignatureCard* S = FindSignature(Name, Fighter);
    TestTrue(Name, S && FString(S->Speaker) == Speaker && FString(S->Event) == Event);
  };
  Check(TEXT("A Grimm Tale 🌹"), TEXT("LITTLERED"), TEXT("HUNTSMAN"), TEXT("CARD-TALE"));
  Check(TEXT("Long Have I Sought You ⚔️"), TEXT("HUNTSMAN"), TEXT("HUNTSMAN"), TEXT("CARD-TRAIL"));
  Check(TEXT("The Wolf's Skin ⚔️"), TEXT("HUNTSMAN"), TEXT("HUNTSMAN"), TEXT("CARD-PELT"));
  Check(TEXT("The Wolf's Skin ⚔️"), TEXT("LITTLERED"), TEXT("LITTLERED"), TEXT("CARD-EYES"));
  TestNull(TEXT("other deck"), FindSignature(TEXT("A Grimm Tale"), TEXT("ARTHUR")));
  TestNull(TEXT("face-down attack"), FindSignature(TEXT(""), TEXT("HUNTSMAN")));
  TestNull(TEXT("wrong combatant"), FindSignature(TEXT("Long Have I Sought You"), TEXT("LITTLERED")));
  TestEqual(TEXT("EN speaker"), SpeakerName(TEXT("HUNTSMAN"), false), FString(TEXT("Huntsman")));
  TestEqual(TEXT("RU speaker"), SpeakerName(TEXT("HUNTSMAN"), true), FString(TEXT("Охотник")));
  return true;
}
#endif

// ---------------------------------------------------------------- loading and plain playback (delegated to AudioDirector)

USoundBase* AS08FlowGameMode::LoadAudio(const FString& SoftPath) {
  return AudioDirector ? AudioDirector->LoadAudio(SoftPath) : nullptr;
}

void AS08FlowGameMode::PlayBankSfx(const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag, float GainMul) {
  if (AudioDirector) AudioDirector->PlayBankSfx(BankId, SoundClass, Tag, NowMs(), GainMul);
}

void AS08FlowGameMode::PlayCueBank(const TCHAR* CueId, const FString& Subject, int32 Seq, const FString& BankId) {
  if (!AudioDirector) return;
  TArray<FString> Lines;
  AudioDirector->PlayCueBank(CueId, Subject, Seq, BankId, NowMs(), Lines);
  WriteCueLines(Lines);
}

void AS08FlowGameMode::DelaySound(int32 InMs, const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag) {
  if (AudioDirector) AudioDirector->DelaySound(NowMs(), InMs, BankId, SoundClass, Tag);
}

// ---------------------------------------------------------------- runtime (delegated to AudioDirector)

void AS08FlowGameMode::InitAudioRuntime() {
  if (AudioDirector) AudioDirector->InitRuntime(ArtHud.PendingTrace);
}

void AS08FlowGameMode::ShutdownAudioRuntime() {
  if (AudioDirector) AudioDirector->Shutdown(NowMs());
}

void AS08FlowGameMode::StartTheme(const FString& Theme) {
  if (AudioDirector) AudioDirector->StartTheme(Theme, NowMs());
}

void AS08FlowGameMode::FlushPendingHits() {
  if (!AudioDirector) return;
  TArray<FString> Lines;
  AudioDirector->FlushPendingHits(NowMs(), Lines);
  WriteCueLines(Lines);
}

void AS08FlowGameMode::TickAudioRuntime() {
  if (!AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  const int64 Now = NowMs();
  A.LastNowMs = Now;
  TArray<FString> Lines;
  // delayed one-shots (dissolve after the settle, VO answers, the result lines)
  for (int32 I = 0; I < A.DelayedSounds.Num();) {
    if (A.DelayedSounds[I].DueMs > Now) {
      ++I;
      continue;
    }
    if (IsHuntsmanReply(A.DelayedSounds[I])) {
      // Game time can advance while the device starves. Never cut off Red or replay a stale exchange.
      if (Now - A.DelayedSounds[I].DueMs > 1000) {
        A.DelayedSounds.RemoveAt(I);
        continue;
      }
      if (A.VoAudio && A.VoAudio->IsPlaying()) {
        ++I;
        continue;
      }
    }
    const FS08DelayedSound D = A.DelayedSounds[I];
    A.DelayedSounds.RemoveAt(I);
    if (D.SoundClass == TEXT("VO")) {
      if (D.VoiceOwnerId.IsEmpty()) OfferVoLine(D.BankId, D.Tag, D.bAnswer);
      else OfferTeamVoLine(D.BankId, D.Tag, D.VoiceOwnerId, D.bAnswer);
    } else {
      if (D.bMuffled && D.LpfCutoffHz > 50.0f) {
        A.PlayFilteredBankSfx(D.BankId, *D.SoundClass, *D.Tag, Now, D.GainMul, true, D.LpfCutoffHz);
      } else {
        PlayBankSfx(D.BankId, *D.SoundClass, *D.Tag, D.GainMul);
      }
      // P1-4: Emit [Thunder rumbles] subtitle WHEN the delayed thunder actually plays, never clobbering active Hero VO!
      const bool bAllowWeatherSub = A.CueSound.GetAudio().bDescribeSounds
#if !UE_BUILD_SHIPPING
                                    || IsWeatherSweepActive()
#endif
          ;
      if (D.bThunderSubtitle && !bBench && !Hud.bGameOver && bAllowWeatherSub &&
          !A.bVoPlaying && Now >= A.SubtitleUntilMs) {
        const bool bRu = FInternationalization::Get().GetCurrentCulture()->GetTwoLetterISOLanguageName() == TEXT("ru");
        const FString Text = S08Weather::SubtitleForThunder(bRu);
        const int32 DurationMs = 2600;
        if (!Text.IsEmpty()) {
          if (!UmHudShowSubtitle(FString(), Text, DurationMs)) {
            if (A.SubtitleBox.IsValid() && A.SubtitleText.IsValid()) {
              A.SubtitleText->SetText(FText::FromString(Text));
              A.SubtitleBox->SetVisibility(EVisibility::HitTestInvisible);
            }
          }
          A.SubtitleUntilMs = Now + DurationMs;
#if !UE_BUILD_SHIPPING
          NotifyWeatherThunderSubtitleEmitted();
#endif
          FS08Trace::Write(FString::Printf(TEXT("WEATHER subtitle preset=- thunder=1 text=\"%s\" t=%lld"), *Text,
                                           static_cast<long long>(Now)));
        }
      }
    }
  }
  // AU-S5: the gaze request waits for the end of a combat staging (the head opens "after combat")
  if (A.bAudioGazeRequestDue && (!MatchPresentation || !MatchPresentation->CombatStage.IsActive())) {
    A.bAudioGazeRequestDue = false;
    PlayBankSfx(TEXT("FX-GAZE-REQUEST"), TEXT("SFX"), TEXT("gaze"));
  }
  if (A.bAudioRecording && A.AudioRecordStopMs > 0 && Now >= A.AudioRecordStopMs) StopAudioRecording(TEXT("result"));
  TickAudioWatchers();
  // music
  const FS08MusicMix Mix = A.Music.Mix(Now);
  if (Mix.bThemeChanged) StartTheme(Mix.Theme);
  const float MusicBus = A.CueSound.ClassGain(TEXT("Music"));
  US08AudioDirectorComponent::ApplyManagedAudioGain(A.MusicL1, Mix.L1 * MusicBus);
  US08AudioDirectorComponent::ApplyManagedAudioGain(A.MusicL2, Mix.L2 * MusicBus);
  for (const FString& Sting : A.Music.TakeStings()) {
    if (Sting == TEXT("STG-MATCH-START") || Sting.StartsWith(TEXT("STG-SIDEKICK")) || Sting == TEXT("STG-HAND-LIMIT")) {
      PlayBankSfx(Sting, Sting == TEXT("STG-HAND-LIMIT") ? TEXT("UI") : TEXT("Music"), TEXT("sting"));
    }
    // the result sting is the CUE-016 sound (PlayResultSting)
  }
  // VO end: the component stopped (the director then takes the next line, the music duck releases)
  if (A.bVoPlaying && (!A.VoAudio || !A.VoAudio->IsPlaying())) {
    US08AudioDirectorComponent::DestroyAudioComp(A.VoAudio);
    A.bVoPlaying = false;
    A.Vo.Finished(Now);
    A.Music.SetVoActive(false, Now);
  }
  // subtitles
  if (A.SubtitleBox.IsValid() && A.SubtitleUntilMs > 0 && Now >= A.SubtitleUntilMs) {
    A.SubtitleBox->SetVisibility(EVisibility::Collapsed);
    A.SubtitleUntilMs = 0;
  }
  // ambience: beds follow the bus volume and the combat duck; spots on their schedule
  const float AmbDuck = A.Music.GetState() == ES08MusicState::Combat ? 0.63f      // -4 dB
                        : A.Music.GetState() == ES08MusicState::HeroFallen ? 0.5f  // -6 dB
                                                                           : 1.0f;
  const float AmbBus = A.CueSound.ClassGain(TEXT("Ambience"));
  const bool bGameOverAudio = Hud.bGameOver || A.Music.GetState() == ES08MusicState::Result;
  if (!bGameOverAudio) {
    for (const TObjectPtr<UAudioComponent>& Bed : A.AmbBeds) {
      US08AudioDirectorComponent::ApplyManagedAudioGain(Bed, AmbBus * AmbDuck * A.BaseAmbWeatherDuck);
    }
    if (Now >= A.WeatherFadeInUntilMs || AmbBus <= KINDA_SMALL_NUMBER) {
      for (const TObjectPtr<UAudioComponent>& Bed : A.WeatherBeds) {
        US08AudioDirectorComponent::ApplyManagedAudioGain(Bed, AmbBus * AmbDuck * A.WeatherBedGain);
      }
    }
  }
  A.PruneFadingWeatherBeds();
  if (!bBench && !bGameOverAudio && A.AmbBeds.Num()) {
    // P1-7: Suppress unsynced base ambience thunder (AMB-BASKERVILLEMANOR-THUNDER) on Weather-managed maps.
    const bool bWeatherOwnsThunder =
        BoardActor && BoardActor->IsMapImageActive() &&
        BoardActor->GetWeatherRuntime().Controller.IsConfigured() &&
        BoardActor->GetWeatherRuntime().Controller.GetMapSpec().bSuppressBaseThunder;
    for (const FS08AmbDueSpot& Spot : A.Ambience.TakeDueWeighted(Now, Lines)) {
      if (bWeatherOwnsThunder && Spot.BankId.Contains(TEXT("THUNDER"), ESearchCase::IgnoreCase)) {
        continue;
      }
      PlayBankSfx(Spot.BankId, TEXT("Ambience"), TEXT("spot"), AmbDuck * Spot.GainMul);
    }
  }
  // idle: 45 s of the own turn without an input (02 §3.2), at most once per turn
  if (A.bAudioMatchStarted && Hud.bViewerTurn && !Hud.bGameOver && !A.bIdleOffered && A.AudioLastInputMs > 0 &&
      Now - A.AudioLastInputMs > 45000 && A.AudioIdleCount < 3) {
    A.bIdleOffered = true;
    ++A.AudioIdleCount;
    const FString ActiveKey = HeroKeyOfOwner(ViewerIdNow());
    AudioOnIdle(ActiveKey.IsEmpty() ? A.AudioOwnHeroKey : ActiveKey);
  }
  WriteCueLines(Lines);
}

// ---------------------------------------------------------------- VO

void AS08FlowGameMode::OfferVoLine(const FString& Event, const FString& SpeakerKey, bool bAnswer, int32 HarpyIndex,
                                  const FString& VoiceOwnerId, const FString& RequiredLine) {
  if (!AudioDirector || SpeakerKey.IsEmpty() || bBench) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  if (!S08AudioCues::HasVoBankAsset(SpeakerKey, Event, HarpyIndex)) return;
  if (SpeakerKey == TEXT("LITTLERED") && A.DelayedSounds.ContainsByPredicate(IsHuntsmanReply) &&
      (Event == TEXT("MOVE") || Event == TEXT("BLOCK") || Event == TEXT("LUNGE") || Event == TEXT("IMPACT"))) return;
  FS08VoOffer Offer;
  Offer.Event = Event;
  Offer.Speaker = SpeakerKey;
  Offer.HarpyIndex = HarpyIndex;
  Offer.RequiredLine = RequiredLine;
  Offer.TMs = NowMs();
  Offer.SpeedMul = CombatSpeedMul();
  Offer.bAnswer = bAnswer;
  const FS08VoDirector VoBefore = A.Vo;
  TArray<FString> Lines;
  const FS08VoDecision D = A.Vo.Offer(Offer, Lines);
  WriteCueLines(Lines);
  if (!D.bPlay) return;
  USoundBase* Sound = LoadAudio(D.Path);
  if (!Sound) {
    A.Vo = VoBefore;
    return;
  }
  const float Gain = A.CueSound.ClassGain(TEXT("VO"));
  if (Gain <= 0.0f) {
    if (!A.bVoPlaying) A.Vo.Finished(NowMs());
    return;
  }
  US08AudioDirectorComponent::DestroyAudioComp(A.VoAudio);
  A.VoAudio = UGameplayStatics::CreateSound2D(this, Sound, Gain, 1.0f, 0.0f, nullptr, false, false);
  if (!A.VoAudio) {
    A.bVoPlaying = false;
    A.Vo.Finished(NowMs());
    return;
  }
  A.VoAudio->Play();
  A.bVoPlaying = true;
  const int32 LenMs = FMath::RoundToInt(Sound->GetDuration() * 1000.0f);
  A.Vo.Started(NowMs(), LenMs);
  // Another audible line supersedes a pending answer to the previous speaker.
  A.DelayedSounds.RemoveAll(IsHuntsmanReply);
  // Only an audible call can invite the sidekick. Leave a scheduled opponent introduction intact.
  if (S08AudioCues::CallsHuntsman(D.LineId) && S08AudioCues::HasHuntsmanPair(MatchState.Fighters, VoiceOwnerId) &&
      !A.DelayedSounds.ContainsByPredicate([](const FS08DelayedSound& Pending) {
        return Pending.SoundClass == TEXT("VO") && Pending.BankId == TEXT("MATCH-START");
      })) {
    DelaySoundVo(TEXT("REPLY"), TEXT("HUNTSMAN"), LenMs + 260, true, VoiceOwnerId);
  }
  A.Music.SetVoActive(true, NowMs());
  // subtitles (UI-ACC-015): the speaker and the line in the interface language; efforts and cries have none
  const FS08AudioSettings& Audio = A.CueSound.GetAudio();
  if (A.SubtitleBox.IsValid() && A.SubtitleText.IsValid() && Audio.bSubtitles) {
    const bool bRu = FInternationalization::Get().GetCurrentCulture()->GetTwoLetterISOLanguageName() == TEXT("ru");
    FString Text = bRu ? D.Ru : D.En;
    if (Text.IsEmpty() && Audio.bDescribeSounds && SpeakerKey == TEXT("HARPY")) {
      Text = bRu ? TEXT("[Гарпия кричит]")
                 : TEXT("[Harpy shrieks]");
    }
    if (!Text.IsEmpty()) {
      const FString Shown = SpeakerKey == TEXT("HARPY") ? Text : SpeakerName(SpeakerKey, bRu) + TEXT(": ") + Text;
      A.SubtitleText->SetText(FText::FromString(Shown));
      A.SubtitleBox->SetVisibility(EVisibility::HitTestInvisible);
      A.SubtitleUntilMs = NowMs() + LenMs + 500;
      // VS-4 HB-41: the UMG capsule (UUmHudSubtitle) shows the line - the Slate box only on -S08SlateHud=sub
      if (UmHudShowSubtitle(SpeakerKey == TEXT("HARPY") ? FString() : SpeakerName(SpeakerKey, bRu), Text, LenMs + 500)) {
        A.SubtitleBox->SetVisibility(EVisibility::Collapsed);
      }
      FS08Trace::Write(FString::Printf(TEXT("VO subtitle line=%s until=%lld"), *D.LineId,
                                       static_cast<long long>(A.SubtitleUntilMs)));
    } else if (A.SubtitleUntilMs > 0) {
      A.SubtitleBox->SetVisibility(EVisibility::Collapsed);
      UmHudHideSubtitle();
      A.SubtitleUntilMs = 0;
      FS08Trace::Write(FString::Printf(TEXT("VO subtitle clear line=%s"), *D.LineId));
    }
  }
}

void AS08FlowGameMode::OfferTeamVoLine(const FString& Event, const FString& TeamKey, const FString& OwnerId,
                                       bool bAnswer, const FString& RequiredLine) {
  if (!AudioDirector) return;
  if (!S08AudioBank::IsWaywardSister(TeamKey)) {
    if (TeamKey == TEXT("HUNTSMAN") && !S08AudioCues::HasHuntsmanPair(MatchState.Fighters, OwnerId)) return;
    OfferVoLine(Event, TeamKey, bAnswer, 1, OwnerId, RequiredLine);
    return;
  }
  if (OwnerId.IsEmpty()) return;
  const TArray<FString> Speakers = S08AudioBank::LivingSisterVoices(MatchState.Fighters, OwnerId, Event);
  if (Speakers.Num() > 0) OfferVoLine(Event, Speakers[AudioDirector->AudioRng.RandRange(0, Speakers.Num() - 1)], bAnswer);
}

FString AS08FlowGameMode::AudioKeyOf(const FString& FighterId, int32* OutHarpyIndex) const {
  const FS08BoardFighter* F = MatchState.FindFighter(FighterId);
  if (!F) return FString();
  const FString Key = S08AudioBank::CharacterKey(F->Name.IsEmpty() ? F->Label : F->Name);
  if (OutHarpyIndex && Key == TEXT("HARPY")) {
    *OutHarpyIndex = S08HeroesV2::HarpyNumber(*F);  // AN-31: one number rule - the tag, the disc and the audio key
  }
  return Key;
}

FString AS08FlowGameMode::HeroKeyOfOwner(const FString& OwnerId) const {
  for (const FS08BoardFighter& F : MatchState.Fighters) {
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
  if (!AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  const int64 Now = NowMs();
  TArray<FString> Lines;
  const FString Viewer = ViewerIdNow();
  // a new game in the same process (back to the lobby, another room): the per-match audio starts over
  const FString GameId = Flow.IsValid() ? Flow->GetRoom().GameId : FString();
  if (A.bAudioMatchStarted && !GameId.IsEmpty() && GameId != A.AudioMatchGameId) ResetAudioMatch();
  const bool bContinuingMatch = A.bAudioMatchStarted;
  // match start: the first applied board with both heroes
  if (!A.bAudioMatchStarted && MatchState.Fighters.Num() && !Viewer.IsEmpty()) {
    A.AudioOwnHeroKey = HeroKeyOfOwner(Viewer);
    FString OppKey;
    FString OppOwnerId;
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      if (F.bIsHero && F.OwnerId != Viewer) {
        OppOwnerId = F.OwnerId;
        OppKey = HeroKeyOfOwner(OppOwnerId);
      }
    }
    if (!A.AudioOwnHeroKey.IsEmpty()) {
      A.bAudioMatchStarted = true;
      A.AudioMatchGameId = GameId;
      // AUD-P2-13: prefer canonical profile id / board catalog English name before legacy CUID lookup.
      FString Board = BoardActor ? BoardActor->GetArtProfileId() : FString();
      if (S08Ambience::MapKeyOf(Board).IsEmpty() && Flow.IsValid()) {
        const FString& RoomBoardId = Flow->GetRoom().BoardId;
        const FString KeyName = Flow->GetBoardKeyName(RoomBoardId);
        Board = !S08Ambience::MapKeyOf(KeyName).IsEmpty() ? KeyName : RoomBoardId;
      }
      A.AudioMapKey = S08Ambience::MapKeyOf(Board);
      A.Vo.NewMatch(Snapshot.SequenceNumber * 7919 + 17);
      const bool bPlayIntro = Snapshot.SequenceNumber <= 1 && (!Flow.IsValid() || !Flow->GetRoom().bResuming);
      if (!bBench) {
        A.Music.StartMatch(S08Ambience::MusicKeyOf(A.AudioMapKey), Now, Lines, bPlayIntro);
        StartAmbience(A.AudioMapKey, Lines);
        StartAudioRecording();
        if (bPlayIntro) {
          // CRD-SHUFFLE + BRD-SETUP: opening deck preparation, then the figures take their cells.
          DelaySound(150, TEXT("CRD-SHUFFLE"), TEXT("SFX"), TEXT("setup"));
          for (const int32 Ms : S08AudioCues::SetupDelays(MatchState.Fighters.Num())) {
            DelaySound(Ms, TEXT("BRD-SETUP"), TEXT("SFX"), TEXT("setup"));
          }
        }
      }
      if (!bBench && bPlayIntro) {
        const FString Matchup = OppKey.IsEmpty() ? FString() : FString::Printf(TEXT("MATCHUP-%s"), *OppKey);
        const bool bMatchup = !Matchup.IsEmpty() && S08AudioCues::UseMatchupIntro(GameId) &&
                              S08AudioCues::HasVoBankAsset(A.AudioOwnHeroKey, Matchup) &&
                              S08AudioBank::VoLines().ContainsByPredicate([&](const FS08VoLine& L) {
                                return L.Fighter == A.AudioOwnHeroKey && L.Event == Matchup;
                              });
        DelaySoundVo(bMatchup ? Matchup : FString(TEXT("MATCH-START")), A.AudioOwnHeroKey, 2600, false, Viewer);
        if (!OppKey.IsEmpty()) DelaySoundVo(TEXT("MATCH-START"), OppKey, 5200, true, OppOwnerId);
      }
      A.AudioLastInputMs = Now;
    }
  }
  // own hand grows: the draw (CUE-005; the starting hand cascades, at most 2 at once - the concurrency of the row);
  // deck grows mid-match: cards shuffled / returned into a deck (CRD-SHUFFLE).
  bool bDeckShuffled = false;
  if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
    if (A.AudioOwnHand >= 0 && Own->HandCount > A.AudioOwnHand) {
      const int32 N = FMath::Min(Own->HandCount - A.AudioOwnHand, 6);
      PlayCueBank(TEXT("CUE-005"), TEXT("hand.own"), Snapshot.SequenceNumber, FString());
      for (int32 I = 1; I < N; ++I) DelaySound(I * 170, TEXT("CRD-DRAW"), TEXT("SFX"), TEXT("draw"));
    }
    if (bContinuingMatch && A.AudioOwnDeck >= 0 && Own->DeckCount > A.AudioOwnDeck) bDeckShuffled = true;
    A.AudioOwnHand = Own->HandCount;
    A.AudioOwnDeck = Own->DeckCount;
  }
  if (const FS09PlayerPanel* Opp = Hud.OpponentPanel()) {
    if (A.AudioOppHand >= 0 && Opp->HandCount > A.AudioOppHand) {
      PlayCueBank(TEXT("CUE-005"), TEXT("hand.opp"), Snapshot.SequenceNumber, FString());
    }
    if (bContinuingMatch && A.AudioOppDeck >= 0 && Opp->DeckCount > A.AudioOppDeck) bDeckShuffled = true;
    A.AudioOppHand = Opp->HandCount;
    A.AudioOppDeck = Opp->DeckCount;
  }
  if (bDeckShuffled && !bBench) PlayBankSfx(TEXT("CRD-SHUFFLE"), TEXT("SFX"), TEXT("shuffle"));
  // Announce new public hero effects and heals. The starting snapshot is announced by the match intro.
  for (const FS08BoardFighter& After : MatchState.Fighters) {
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
        PlayCueBank(TEXT("CUE-014"), After.Id, Snapshot.SequenceNumber, TEXT("FX-LITTLERED-BASKET"));
        OfferVoLine(TEXT("ABILITY"), TEXT("LITTLERED"));
      } else if (After.HeroSlug == TEXT("alice")) {
        // AUD-P1-18: Alice size lives in metadata.heroStances[playerId] ('big'/'small'); keep effects fallback.
        const FString NewStance = FS08Contracts::HeroStanceForPlayer(Snapshot, After.OwnerId);
        const FString OldStance =
            MatchPresentation && MatchPresentation->bHasPrevApplied
                ? FS08Contracts::HeroStanceForPlayer(MatchPresentation->PrevApplied, After.OwnerId)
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
  if (bDiscardDraft && !A.bAudioDiscardDraft && Now - A.AudioHandLimitMs > 20000) {
    A.AudioHandLimitMs = Now;
    A.Music.Sting(TEXT("STG-HAND-LIMIT"), 1000, Now, Lines);
  }
  A.bAudioDiscardDraft = bDiscardDraft;
  WriteCueLines(Lines);
}

void AS08FlowGameMode::StartAmbience(const FString& MapKey, TArray<FString>& OutLines) {
  if (AudioDirector) AudioDirector->StartAmbience(MapKey, NowMs(), OutLines);
}

void AS08FlowGameMode::AudioOnAttackDeclared(const FString& AttackerId, int32 Seq, bool bAbilityBoost) {
  if (!AudioDirector) return;
  TArray<FString> Lines;
  AudioDirector->Music.CombatBegin(NowMs(), Lines);
  WriteCueLines(Lines);
  PlayCueBank(TEXT("CUE-008"), AttackerId, Seq, FString());
  int32 Harpy = 1;
  const FString Key = AudioKeyOf(AttackerId, &Harpy);
  // AU-S5 CUE-014: Arthur's ability boost - the attacker knows it now; the defender hears it at the reveal (the boost
  // card id is stripped from its combat info)
  AudioDirector->bAudioBoostDeclared = bAbilityBoost && Key == TEXT("ARTHUR");
  FS08Trace::Write(FString::Printf(TEXT("AUDIO attack seq=%d key=%s abilityBoost=%d"), Seq, Key.IsEmpty() ? TEXT("-") : *Key,
                                   bAbilityBoost ? 1 : 0));
  if (AudioDirector->bAudioBoostDeclared) PlayCueBank(TEXT("CUE-014"), AttackerId, Seq, TEXT("FX-ARTHUR-BOOST"));
  OfferVoLine(TEXT("ATTACK"), Key, false, Harpy);
}

void AS08FlowGameMode::AudioOnDefensePlayed(const FString& TargetId, int32 Seq) {
  PlayCueBank(TEXT("CUE-009"), TargetId, Seq, FString());
  int32 Harpy = 1;
  const FString Key = AudioKeyOf(TargetId, &Harpy);
  if (Key != TEXT("HARPY")) OfferVoLine(TEXT("DEFEND"), Key);  // impersonal line: the card is still face down
}

void AS08FlowGameMode::AudioOnCombatEvent(const FS09CombatStageEvent& Event) {
  if (!AudioDirector || !MatchPresentation) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  const FS09CombatStage& Stage = MatchPresentation->CombatStage;
  const FS09CombatStageInput& In = Stage.GetInput();
  const FS09CombatReveal& R = In.Reveal;
  switch (Event.Type) {
    case ES09CombatEvent::FlipAttack:
      PlayCueBank(TEXT("CUE-010"), TEXT("card.attack"), In.Seq, TEXT("CRD-FLIP"));
      if (!A.bAudioBoostDeclared && R.Boosts.Num() > 0 && AudioKeyOf(In.AttackerId) == TEXT("ARTHUR")) {
        PlayCueBank(TEXT("CUE-014"), In.AttackerId, In.Seq, TEXT("FX-ARTHUR-BOOST"));
      }
      A.bAudioBoostDeclared = false;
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
      if (A.bAudioBoostFizzle) {  // the attack card was cancelled: its boost goes out without effect
        A.bAudioBoostFizzle = false;
        PlayBankSfx(TEXT("FX-ARTHUR-BOOST-FIZZLE"), TEXT("SFX"), TEXT("fizzle"));
      }
      // signature cards speak from the reveal on (public)
      if (R.bAttackKnown) {
        const FString AttackerKey = AudioKeyOf(In.AttackerId);
        if (const FSignatureCard* S = FindSignature(R.Attack.Name, AttackerKey)) {
          if (*S->Speaker) OfferVoLine(S->Event, S08AudioBank::IsWaywardSister(AttackerKey) ? AttackerKey : S->Speaker,
                                       false, 1, FString(), S->RequiredLine);
          const FString Fx(S->Fx);
          if (Fx.StartsWith(TEXT("FX-")) || Fx.StartsWith(TEXT("DIO-"))) {
            PlayBankSfx(Fx, TEXT("SFX"), TEXT("card"));
          }
        }
      }
      if (R.bDefenseKnown && !R.bNoDefense) {
        const FString DefenderKey = AudioKeyOf(In.TargetId);
        if (const FSignatureCard* S = FindSignature(R.Defense.Name, DefenderKey)) {
          if (*S->Speaker) OfferVoLine(S->Event, S08AudioBank::IsWaywardSister(DefenderKey) ? DefenderKey : S->Speaker,
                                       false, 1, FString(), S->RequiredLine);
          if (FCString::Strcmp(S->Fx, TEXT("FX-HISS")) == 0 || FCString::Strcmp(S->Fx, TEXT("FX-BRUCELEE-WATER")) == 0 ||
              FString(S->Fx).StartsWith(TEXT("FX-LITTLERED-CARD-"))) {
            PlayBankSfx(S->Fx, TEXT("SFX"), TEXT("card"));
          }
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
      if (In.AbilityAttackBonus > 0) {
        const FS08BoardFighter* Fighter = FindFighter(In.AttackerId);
        if (Fighter) {
          if (BoardActor && Fighter->IsAlive()) BoardActor->PlayConfirmPulse(Fighter->X, Fighter->Y, false);
          const FString OwnerKey = HeroKeyOfOwner(Fighter->OwnerId);
          OfferVoLine(TEXT("ABILITY"), OwnerKey);
          if (OwnerKey == TEXT("ANCIENTLESHEN")) {
            PlayBankSfx(TEXT("FX-LESHEN-HEART"), TEXT("SFX"), TEXT("ability"));
          }
        }
      }
      break;
    }
    case ES09CombatEvent::Lunge: {
      if (Stage.LungePlayRate() <= 0.0f) break;  // speed "none": no lunge, no whoosh (02 §5.6)
      const FString Key = AudioKeyOf(In.AttackerId);
      PlayBankSfx(S08AudioBank::FighterBank(S08AudioBank::EFighterSound::Lunge, Key), TEXT("SFX"), TEXT("lunge"));
      if (Key == TEXT("LITTLERED")) OfferVoLine(TEXT("LUNGE"), Key);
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
      Hit.BankId = bIllusion ? FString(TEXT("CMB-BLOCK-ILLUSION"))
                             : S08AudioBank::FighterBank(S08AudioBank::EFighterSound::Block, AudioKeyOf(In.TargetId));
      PlayCueSound(Hit);
      if (!bIllusion && AudioKeyOf(In.TargetId) == TEXT("LITTLERED")) {
        OfferVoLine(TEXT("BLOCK"), TEXT("LITTLERED"));
      }
      break;
    }
    case ES09CombatEvent::End: {
      if (In.Damage == 0 && AudioKeyOf(In.AttackerId) == TEXT("ANGEL")) {
        OfferVoLine(TEXT("ABILITY"), TEXT("ANGEL"));
      }
      TArray<FString> Lines;
      A.Music.CombatEnd(NowMs(), Lines);
      WriteCueLines(Lines);
      break;
    }
    default:
      break;
  }
}

void AS08FlowGameMode::AudioOnHit(const FString& FighterId, int32 Seq, int64 DueMs) {
  if (!AudioDirector || !MatchPresentation) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  const FS09CombatStage& Stage = MatchPresentation->CombatStage;
  // the hit type of the attacker (02 §4.5); outside a staged combat: the effect / exhaustion hit
  const bool bStaged = Stage.IsActive() && Stage.GetInput().TargetId == FighterId;
  const FS09CombatStageInput& In = Stage.GetInput();
  int32 Damage = bStaged ? In.Damage : 0;
  const FS08BoardFighter* Target = MatchState.FindFighter(FighterId);
  if (!bStaged && Target) {
    if (const int32* Last = A.AudioLastHp.Find(FighterId)) Damage = FMath::Max(0, *Last - Target->Health);
  }
  FString Bank = bStaged ? S08AudioBank::FighterBank(S08AudioBank::EFighterSound::Hit, AudioKeyOf(In.AttackerId))
                         : FString(TEXT("CMB-HIT-MAGIC"));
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
  A.PendingHits.Add(Pending);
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
    A.Music.HeroHp(Target->Health, Target->MaxHealth, NowMs(), Lines);
    WriteCueLines(Lines);
    if (!A.AudioLowHpDone.Contains(FighterId)) {
      A.AudioLowHpDone.Add(FighterId);
      if (BoardActor) BoardActor->SetWeatherFinalStand(true);
      OfferVoLine(TEXT("LOW-HP"), Key);
      if (Key == TEXT("LITTLERED") && S08AudioCues::HasHuntsmanPair(MatchState.Fighters, Target->OwnerId)) {
        DelaySoundVo(TEXT("ALLY-LOW"), TEXT("HUNTSMAN"), 3250, false, Target->OwnerId);
      } else if (Key == TEXT("ARTHUR")) {
        DelaySoundVo(TEXT("ALLY-LOW"), TEXT("MERLIN"), 2600);  // Merlin answers, if alive (the director drops it if not)
      }
    }
  }
  // The defender keeps the first opportunity to speak. Never mask the lethal cue.
  if (!bLethal && !(bStaged && In.bLethal) && Damage > 0) {
    if (Key == TEXT("LITTLERED")) PlayBankSfx(TEXT("CMB-REACT-LITTLERED"), TEXT("SFX"), TEXT("reaction"));
    if (bStaged && AudioKeyOf(In.AttackerId) == TEXT("LITTLERED")) {
      OfferVoLine(TEXT("IMPACT"), TEXT("LITTLERED"));
    }
  }
  if (Target) A.AudioLastHp.Add(FighterId, Target->Health);
}

void AS08FlowGameMode::DelaySoundVo(const FString& Event, const FString& Speaker, int32 InMs, bool bAnswer,
                                    const FString& OwnerId) {
  if (AudioDirector) AudioDirector->DelaySoundVo(NowMs(), Event, Speaker, InMs, bAnswer, OwnerId);
}

void AS08FlowGameMode::AudioOnDeath(const FString& FighterId, bool bHero, int32 Seq, int32 DissolveAtMs) {
  if (!AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  int32 Harpy = 1;
  const FString Key = AudioKeyOf(FighterId, &Harpy);
  const FS08BoardFighter* F = MatchState.FindFighter(FighterId);
  PlayCueBank(TEXT("CUE-013"), FighterId, Seq, S08AudioBank::FighterBank(S08AudioBank::EFighterSound::Death, Key));
  DelaySound(FMath::Max(0, DissolveAtMs), TEXT("DTH-DISSOLVE"), TEXT("SFX"), TEXT("dissolve"));
  OfferVoLine(TEXT("DEATH"), Key, false, Harpy);
  TArray<FString> Lines;
  const bool bSister = F && S08AudioBank::IsWaywardSister(Key);
  const bool bTeamAlive = bSister && !S08AudioBank::LivingSisterVoices(MatchState.Fighters, F->OwnerId).IsEmpty();
  if (bSister ? !bTeamAlive : bHero) {
    A.Music.HeroFallen(NowMs(), Lines);
  } else if (F) {
    // a sidekick: its hero grieves, the killer gloats, the music marks it (own: the hero's motif; enemy: an accent)
    const FString OwnerHero = HeroKeyOfOwner(F->OwnerId);
    if (!OwnerHero.IsEmpty()) DelaySoundVo(TEXT("ALLY-DOWN"), OwnerHero, 1400, false, F->OwnerId);
    A.Music.SidekickDown(F->OwnerId == ViewerIdNow() ? A.AudioOwnHeroKey : FString(), Seq, NowMs(), Lines);
    if (MatchPresentation && MatchPresentation->CombatStage.IsActive() &&
        MatchPresentation->CombatStage.GetInput().TargetId == FighterId) {
      int32 KillerHarpy = 1;
      const FString Killer = AudioKeyOf(MatchPresentation->CombatStage.GetInput().AttackerId, &KillerHarpy);
      if (S08AudioBank::IsWaywardSister(Killer) || Killer == TEXT("HUNTSMAN")) {
        if (const FS08BoardFighter* Actor = FindFighter(MatchPresentation->CombatStage.GetInput().AttackerId)) {
          // Give the bereaved hero's line (+1.4 s) its normal 3 s window.
          const int32 DelayMs = Killer == TEXT("HUNTSMAN") ? 4600 : 2600;
          DelaySoundVo(TEXT("ENEMY-DOWN"), Killer, DelayMs, false, Actor->OwnerId);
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
  const FString HeroKey = HeroKeyOfOwner(Card.OwnerId);
  PlayCueBank(TEXT("CUE-006"), Card.OwnerId, Seq,
              HeroKey == TEXT("LITTLERED") ? TEXT("FX-LITTLERED-SCHEME") : TEXT("CRD-SCHEME"));
  if (HeroKey == TEXT("LOKI") && Card.Card.Name.StartsWith(TEXT("Trick:"), ESearchCase::IgnoreCase)) {
    OfferVoLine(TEXT("ABILITY"), HeroKey);
    return;
  }
  if (const FSignatureCard* S = FindSignature(Card.Card.Name, HeroKey)) {
    const bool bPrivate = FCString::Strcmp(S->Name, TEXT("Prophecy")) == 0;
    if (*S->Fx && (!bPrivate || !Card.bOpponent)) DelaySound(450, S->Fx, TEXT("SFX"), TEXT("scheme"));
    if (*S->Speaker) OfferTeamVoLine(S->Event, S->Speaker, Card.OwnerId, false, S->RequiredLine);
    if (FCString::Strcmp(S->Name, TEXT("Winged Frenzy")) == 0) DelaySoundVo(TEXT("FRENZY"), TEXT("HARPY"), 900);
  } else {
    OfferTeamVoLine(TEXT("SCHEME"), HeroKey, Card.OwnerId);
  }
}

void AS08FlowGameMode::AudioOnTurn(bool bOwnTurn) {
  if (!bOwnTurn || !AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  A.AudioLastInputMs = NowMs();
  A.bIdleOffered = false;
  const FString TurnKey = HeroKeyOfOwner(ViewerIdNow());
  const FString ActiveKey = TurnKey.IsEmpty() ? A.AudioOwnHeroKey : TurnKey;
  if (A.AudioOwnTurns++ > 0) {
    if (ActiveKey == TEXT("BLOODYMARY") && Hud.ActionsRemaining >= 3) {
      OfferTeamVoLine(TEXT("ABILITY"), ActiveKey, ViewerIdNow());
    } else {
      OfferTeamVoLine(TEXT("TURN-START"), ActiveKey, ViewerIdNow());
    }
  }
}

FString AS08FlowGameMode::AudioOnResult() {
  if (!AudioDirector) return FString();
  US08AudioDirectorComponent& A = *AudioDirector;
  TArray<FString> Lines;
  // AUD-P2-17: map mutual-destruction draw to ES08MatchOutcome::Draw (never STG-LOSE).
  const ES08MatchOutcome Outcome = Hud.bDraw          ? ES08MatchOutcome::Draw
                                   : !Hud.bWinnerKnown ? ES08MatchOutcome::Aborted
                                   : Hud.bViewerWon    ? ES08MatchOutcome::Win
                                                       : ES08MatchOutcome::Lose;
  const FString Sting = A.Music.Result(Outcome, A.AudioOwnHeroKey, NowMs(), Lines);
  WriteCueLines(Lines);
  for (const TObjectPtr<UAudioComponent>& Bed : A.AmbBeds) {
    if (Bed) Bed->FadeOut(2.0f, 0.0f);
  }
  // P1-3: Smoothly fade out weather beds and drop any queued delayed thunder on GAME_OVER.
  A.StopWeatherAudio(2.0f);
  A.DelayedSounds.RemoveAll([](const FS08DelayedSound& D) { return D.Tag == TEXT("weather-thunder"); });
  A.Ambience.Stop();
  if (Outcome == ES08MatchOutcome::Win || Outcome == ES08MatchOutcome::Lose) {
    const FString ActiveKey = HeroKeyOfOwner(ViewerIdNow());
    QueueResultAudio(ActiveKey.IsEmpty() ? A.AudioOwnHeroKey : ActiveKey, Outcome == ES08MatchOutcome::Win);
  }
  if (A.bAudioRecording) A.AudioRecordStopMs = NowMs() + 8000;  // the sting, the theme and the last line are in
  return Sting;
}

void AS08FlowGameMode::AudioOnIdle(const FString& Speaker) {
  if (Speaker == TEXT("LITTLERED")) PlayBankSfx(TEXT("FX-LITTLERED-IDLE"), TEXT("SFX"), TEXT("idle"));
  OfferTeamVoLine(TEXT("IDLE"), Speaker, ViewerIdNow());
}

void AS08FlowGameMode::QueueResultAudio(const FString& Speaker, bool bWin) {
  if (Speaker == TEXT("LITTLERED")) {
    DelaySound(3200, bWin ? TEXT("FX-LITTLERED-VICTORY") : TEXT("FX-LITTLERED-DEFEAT"), TEXT("SFX"), TEXT("result"));
  }
  DelaySoundVo(bWin ? TEXT("VICTORY") : TEXT("DEFEAT"), Speaker, 3900, false, ViewerIdNow());
}

void AS08FlowGameMode::NoteAudioInput() {
  if (AudioDirector) AudioDirector->NoteAudioInput(NowMs());
}

// ---------------------------------------------------------------- AU-S5 (delegated to AudioDirector)

void AS08FlowGameMode::AudioOnStage(ES08Stage OldStage, ES08Stage NewStage) {
  if (!AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  TArray<FString> Lines;
  if (OldStage == ES08Stage::Room && NewStage != ES08Stage::Room) {
    A.DelayedSounds.RemoveAll(
        [](const FS08DelayedSound& D) { return D.SoundClass == TEXT("VO") && D.BankId == TEXT("SELECT"); });
  }
  if (OldStage == ES08Stage::Started && NewStage != ES08Stage::Started) {
    StopAudioRecording(TEXT("leave"));
    StopMatchVoice(TEXT("leave"));
    A.StopAmbienceBedsAndEvictPerMatch();
  }
  // the match begins: the host's countdown screen (SC-18) plays UI-ROOM-COUNT-GO itself at its end; the guest has no
  // countdown - the start sounds here unless the screen played it just before
  if (OldStage == ES08Stage::Room && NewStage == ES08Stage::Started && Flow.IsValid() && !Flow->GetRoom().bResuming &&
      NowMs() - A.AudioRoomCountGoMs > 8000) {
    PlayBankSfx(TEXT("UI-ROOM-COUNT-GO"), TEXT("UI"), TEXT("room"));
  }
  // the menu theme outside the match from the end of BOOT on (visual SC-03): the login and the lobby full, the room
  // quiet (no drums) while the players get ready
  if (!bBench && (NewStage == ES08Stage::Login || NewStage == ES08Stage::Lobby || NewStage == ES08Stage::Room) &&
      OldStage != NewStage) {
    A.Music.Menu(NowMs(), NewStage == ES08Stage::Room, Lines);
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
  if (AudioDirector) {
    AudioDirector->StopMatchVoice(Reason, NowMs(), [this]() { UmHudHideSubtitle(); });
  }
}

void AS08FlowGameMode::ResetAudioMatch() {
  if (AudioDirector) AudioDirector->ResetAudioMatch();
  if (BoardActor) BoardActor->SetWeatherFinalStand(false);
}

void AS08FlowGameMode::AudioOnPendingOpen(const FString& HeadId) {
  if (!AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  if (A.AudioOwnHeroKey == TEXT("DRJILLTRENT") && HeadId.StartsWith(TEXT("jill-gadget:"))) {
    OfferVoLine(TEXT("ABILITY"), A.AudioOwnHeroKey);
    return;
  }
  if (A.AudioOwnHeroKey == TEXT("CHUPACABRA") && HeadId.StartsWith(TEXT("ability-chupacabra-draw-"))) {
    OfferVoLine(TEXT("ABILITY"), A.AudioOwnHeroKey);
    return;
  }
  if (A.AudioOwnHeroKey == TEXT("LOKI") && HeadId.StartsWith(TEXT("loki-return:"))) {
    OfferVoLine(TEXT("CARD-RECOVERY"), A.AudioOwnHeroKey);
    return;
  }
  // the presenter's Observe already gates the reopen of one head (the server reuses the id every turn)
  if (!S08AudioCues::IsMedusaGazeHead(HeadId)) return;
  A.AudioGazeHeadId = HeadId;
  A.bAudioGazeRequestDue = true;
}

void AS08FlowGameMode::AudioOnPendingAnswered(const FString& HeadId, const FString& FighterId, bool bUsed,
                                              const FString& Type) {
  if (!AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  // a card made this player discard (DISCARD_CARDS): the cards leave the hand with the forced-discard sweep
  if (bUsed && Type == TEXT("DISCARD_CARDS")) PlayBankSfx(TEXT("CRD-FORCED-DISCARD"), TEXT("SFX"), TEXT("discard"));
  if (bUsed && HeadId.StartsWith(TEXT("genie-wish:"))) OfferVoLine(TEXT("ABILITY"), TEXT("THEGENIE"));
  if (bUsed && HeadId.StartsWith(TEXT("yennenga-damage:"))) OfferVoLine(TEXT("ABILITY"), TEXT("YENNENGA"));
  if (bUsed && HeadId.StartsWith(TEXT("ability-robin-hood-move-"))) OfferVoLine(TEXT("ABILITY"), TEXT("ROBINHOOD"));
  if (bUsed && HeadId.StartsWith(TEXT("ability-bruce-lee-move-"))) OfferVoLine(TEXT("ABILITY"), TEXT("BRUCELEE"));
  if (bUsed && A.AudioOwnHeroKey == TEXT("SHERLOCKHOLMES") &&
      (Type == TEXT("CARD_VALUE_CHOICE") || Type == TEXT("REVEALED_CARD_CHOICE") ||
       (Type == TEXT("CHOOSE_ONE") &&
        (CommandUi.PendingChoice.Mode.Equals(TEXT("NUMBER"), ESearchCase::IgnoreCase) ||
         HeadId.Contains(TEXT("sherlock"), ESearchCase::IgnoreCase))))) {
    OfferVoLine(TEXT("ABILITY"), TEXT("SHERLOCKHOLMES"));
  }
  if (!S08AudioCues::IsMedusaGazeHead(HeadId)) return;
  A.bAudioGazeRequestDue = false;
  A.AudioGazeHeadId.Reset();
  if (bUsed) {
    PlayCueBank(TEXT("CUE-014"), FighterId.IsEmpty() ? HeadId : FighterId,
                Flow.IsValid() ? Flow->GetAppliedSnapshot().SequenceNumber : -1, TEXT("FX-GAZE-BEAM"));
  } else {
    PlayBankSfx(TEXT("FX-GAZE-DECLINE"), TEXT("SFX"), TEXT("gaze"));
  }
}

void AS08FlowGameMode::AudioOnDraftOpen(const FString& ManeuverId, int32 Movable) {
  if (!AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  if (Movable < 2 || ManeuverId.IsEmpty() || ManeuverId == A.AudioDraftManeuverId) return;
  A.AudioDraftManeuverId = ManeuverId;
  PlayBankSfx(TEXT("BRD-CANDIDATES"), TEXT("SFX"), TEXT("candidates"));
  if (A.AudioOwnHeroKey == TEXT("SINBAD") && A.AudioOwnTurns > 1) OfferVoLine(TEXT("ABILITY"), TEXT("SINBAD"));
  if (A.AudioOwnHeroKey == TEXT("BIGFOOT") && A.AudioOwnTurns > 1) OfferVoLine(TEXT("ABILITY"), TEXT("BIGFOOT"));
}

void AS08FlowGameMode::AudioOnEffectTrail(int32 Seq, const TArray<FString>& Pushed) {
  if (AudioDirector) AudioDirector->AudioOnEffectTrail(Seq, Pushed);
}

void AS08FlowGameMode::AudioTickDeadline() {
  if (AudioDirector) AudioDirector->AudioTickDeadline(CommandUi.Mode, CommandUi.Combat, NowMs());
}

void AS08FlowGameMode::StartAudioRecording() {
  if (AudioDirector) AudioDirector->StartAudioRecording(NowMs());
}

void AS08FlowGameMode::StopAudioRecording(const TCHAR* Why) {
  if (AudioDirector) AudioDirector->StopAudioRecording(Why, NowMs());
}

void AS08FlowGameMode::InstallMasterLimiter() {
  if (AudioDirector) AudioDirector->InstallMasterLimiter(ArtHud.PendingTrace);
}

void AS08FlowGameMode::RemoveMasterLimiter() {
  if (AudioDirector) AudioDirector->RemoveMasterLimiter();
}

void AS08FlowGameMode::AudioOnRoom(const FS08RoomState& Room) {
  if (AudioDirector) {
    const FString Viewer = Flow.IsValid() ? Flow->GetUserId() : FString();
    AudioDirector->AudioOnRoom(Room, Viewer, NowMs());
  }
}

void AS08FlowGameMode::AudioOnRevive(const FString& FighterId) {
  const FString Key = AudioKeyOf(FighterId);
  if (Key == TEXT("HARPY")) PlayBankSfx(TEXT("FX-HARPY-RETURN"), TEXT("SFX"), TEXT("revive"));
  else if (Key == TEXT("SUNWUKONGCLONE")) OfferVoLine(TEXT("ABILITY"), TEXT("SUNWUKONG"));
  else if (Key == TEXT("YENNENGAARCHER")) OfferVoLine(TEXT("ABILITY"), TEXT("YENNENGA"));
}

void AS08FlowGameMode::AudioOnSkippedEffect() {
  if (AudioDirector) AudioDirector->AudioOnSkippedEffect(NowMs());
}

void AS08FlowGameMode::AudioNotePlace(const FString& FighterId, int32 Seq) {
  if (AudioDirector) AudioDirector->AudioNotePlace(FighterId, Seq);
}

void AS08FlowGameMode::TickAudioWatchers() {
  if (!AudioDirector) return;
  US08AudioDirectorComponent& A = *AudioDirector;
  // panels: the deck lists (K / Shift+K) and the discard browser (D)
  const bool bDeck = DeckPanel.IsOpen();
  if (bDeck != A.bAudioDeckPanelOpen) PlayBankSfx(bDeck ? TEXT("UI-PANEL-OPEN") : TEXT("UI-PANEL-CLOSE"), TEXT("UI"), TEXT("panel"));
  A.bAudioDeckPanelOpen = bDeck;
  if (bDiscardBrowserOpen != A.bAudioDiscardOpen) {
    PlayBankSfx(bDiscardBrowserOpen ? TEXT("UI-PANEL-OPEN") : TEXT("UI-PANEL-CLOSE"), TEXT("UI"), TEXT("panel"));
  }
  A.bAudioDiscardOpen = bDiscardBrowserOpen;
  // the card inspector: open, then a page per other card
  if (bInspecting && !A.bAudioInspecting) {
    PlayBankSfx(TEXT("CRD-INSPECT-OPEN"), TEXT("SFX"), TEXT("inspect"));
  } else if (bInspecting && InspectedCard.InstanceId != A.AudioInspectedId) {
    PlayBankSfx(TEXT("CRD-INSPECT-PAGE"), TEXT("SFX"), TEXT("inspect"));
  }
  A.bAudioInspecting = bInspecting;
  A.AudioInspectedId = bInspecting ? InspectedCard.InstanceId : FString();
  // the boost slot of an open maneuver draft: a card put in by the player (a snapshot re-baselines it silently)
  if (CommandUi.Mode == ES09CommandMode::ManeuverDraft && !CommandUi.BoostCardId.IsEmpty() &&
      CommandUi.BoostCardId != A.AudioBoostCardId) {
    PlayBankSfx(TEXT("CRD-BOOST-PLACE"), TEXT("SFX"), TEXT("boost"));
  }
  A.AudioBoostCardId = CommandUi.BoostCardId;
  // the live stream of the match (the reconnect banner keys off the same state): lost for 1.5 s / back
  if (Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && A.bAudioMatchStarted && !bBench) {
    const int64 Now = NowMs();
    const bool bReady = Flow->IsStreamReady();
    if (bReady) {
      A.bAudioStreamSeenReady = true;
      A.AudioStreamDownSinceMs = -1;
      if (A.bAudioNetLost) {
        A.bAudioNetLost = false;
        TArray<FString> Lines;
        A.Music.SetDisconnected(false, Now, Lines);
        WriteCueLines(Lines);
        PlayCueBank(TEXT("CUE-018"), TEXT("net"), Hud.SequenceNumber, FString());
      }
    } else if (A.bAudioStreamSeenReady && !A.bAudioNetLost) {
      if (A.AudioStreamDownSinceMs < 0) A.AudioStreamDownSinceMs = Now;
      if (Now - A.AudioStreamDownSinceMs >= 1500) {
        A.bAudioNetLost = true;
        TArray<FString> Lines;
        A.Music.SetDisconnected(true, Now, Lines);
        WriteCueLines(Lines);
        PlayCueBank(TEXT("CUE-017"), TEXT("net"), Hud.SequenceNumber, FString());
      }
    }
  }
}

void AS08FlowGameMode::PlayScreenSound(FName BankId) {
  if (AudioDirector) AudioDirector->PlayScreenSound(BankId, NowMs());
}

void AS08FlowGameMode::SetAudioPaused(bool bPaused) {
  if (AudioDirector) AudioDirector->SetAudioPaused(bPaused, NowMs());
}

void AS08FlowGameMode::PlayHeroSelectSting(const FString& HeroName) {
  if (AudioDirector) AudioDirector->PlayHeroSelectSting(HeroName, NowMs());
}

void AS08FlowGameMode::TickBoardWeather(float DeltaSeconds) {
  if (!BoardActor) return;
  FS08WeatherFrameState State;
  BoardActor->TickWeather(DeltaSeconds, static_cast<double>(Elapsed), S08IconMotion::IsReducedMotion(), State);
  const bool bAudioQaActive = LiveTune.IsValid() && LiveTune->State == FS08LiveTuneSession::EState::AudioQa;
  if (AudioDirector && (!bBench || bAudioQaActive)) {
    const bool bGameOverAudio = Hud.bGameOver || AudioDirector->Music.GetState() == ES08MusicState::Result;
    if (bGameOverAudio) {
      // P1-3: Never re-activate weather beds, thunder, spots, or subtitles once the match reached GAME_OVER.
      if (!AudioDirector->WeatherBeds.IsEmpty()) {
        AudioDirector->StopWeatherAudio(2.0f);
      }
      return;
    }
    const int64 Now = NowMs();
    AudioDirector->ApplyWeatherAudio(State.AudioBeds, State.AudioIntensity, State.bMuffled, State.LpfCutoffHz,
                                     State.BaseAmbDuckLinear, Now);
    const float AmbDuck = AudioDirector->Music.GetState() == ES08MusicState::Combat       ? 0.63f
                          : AudioDirector->Music.GetState() == ES08MusicState::HeroFallen ? 0.5f
                                                                                          : 1.0f;
    // P0-1: Play scheduled weather audio spots (WTH-BLIZZARD-GUST, DIO-ICE-CRACK, DIO-ELECTRIC-ZAP, etc.) with LPF!
    for (const FS08WeatherSpotEvent& Spot : State.SpotEvents) {
      if (!Spot.BankId.IsEmpty()) {
        AudioDirector->PlayFilteredBankSfx(Spot.BankId, TEXT("Ambience"), TEXT("weather-spot"), Now,
                                           Spot.GainMul * AmbDuck, Spot.bMuffled, Spot.LpfCutoffHz);
      }
    }
    for (const FS08WeatherThunderEvent& Ev : State.ThunderEvents) {
      if (!Ev.BankId.IsEmpty()) {
        AudioDirector->TriggerWeatherThunder(Ev.BankId, Ev.DelayMs, Ev.bMuffled, Ev.LpfCutoffHz, Now, Ev.bEmitSubtitle);
      }
    }
    // UI-ACC-016 (bDescribeSounds): preset transition caption (throttled >= 20 s; never clobbers active Hero VO!).
    const bool bAllowPresetSub = AudioDirector->CueSound.GetAudio().bDescribeSounds
#if !UE_BUILD_SHIPPING
                                 || IsWeatherSweepActive()
#endif
        ;
    if (!bBench && bAllowPresetSub && !State.SubtitleEventPreset.IsEmpty() &&
        !AudioDirector->bVoPlaying && Now >= AudioDirector->SubtitleUntilMs) {
      const bool bRu = FInternationalization::Get().GetCurrentCulture()->GetTwoLetterISOLanguageName() == TEXT("ru");
      const FS08WeatherPresetSpec& TargetPreset = BoardActor->GetWeatherRuntime().Controller.GetTargetPreset();
      FString Text = bRu ? TargetPreset.SubtitleRu : TargetPreset.SubtitleEn;
      if (Text.IsEmpty()) Text = S08Weather::SubtitleForPreset(State.SubtitleEventPreset, bRu);
      const int32 DurationMs = 3200;
      if (!Text.IsEmpty()) {
        if (!UmHudShowSubtitle(FString(), Text, DurationMs)) {
          if (AudioDirector->SubtitleBox.IsValid() && AudioDirector->SubtitleText.IsValid()) {
            AudioDirector->SubtitleText->SetText(FText::FromString(Text));
            AudioDirector->SubtitleBox->SetVisibility(EVisibility::HitTestInvisible);
          }
        }
        AudioDirector->SubtitleUntilMs = Now + DurationMs;
        FS08Trace::Write(FString::Printf(TEXT("WEATHER subtitle preset=%s thunder=0 text=\"%s\" t=%lld"),
                                         *State.SubtitleEventPreset, *Text, static_cast<long long>(Now)));
      }
    }
  }
}
