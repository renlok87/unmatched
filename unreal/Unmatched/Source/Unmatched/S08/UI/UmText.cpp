#include "UmText.h"

#include "Internationalization/Culture.h"
#include "Internationalization/Internationalization.h"
#include "Internationalization/StringTable.h"
#include "Internationalization/StringTableCore.h"
#include "Internationalization/StringTableRegistry.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

DEFINE_LOG_CATEGORY_STATIC(LogUmText, Log, All);

namespace UmText {
namespace {
constexpr int32 NumTables = 4;
const TCHAR* const GPaths[NumTables] = {
    TEXT("/Game/UI/Localization/ST_Hud.ST_Hud"),
    TEXT("/Game/UI/Localization/ST_Screens.ST_Screens"),
    TEXT("/Game/UI/Localization/ST_Why.ST_Why"),
    TEXT("/Game/UI/Localization/ST_Ms.ST_Ms"),
};

int32 Index(EUmTable Table) { return FMath::Clamp(static_cast<int32>(Table), 0, NumTables - 1); }

/** The registered table; loads the asset once (UStringTable registers itself on load) and keeps it rooted. */
FStringTableConstPtr FindTable(EUmTable Table) {
  const FName Id = TableId(Table);
  FStringTableConstPtr Found = FStringTableRegistry::Get().FindStringTable(Id);
  if (!Found.IsValid()) {
    if (UStringTable* Asset = LoadObject<UStringTable>(nullptr, GPaths[Index(Table)], nullptr, LOAD_NoWarn | LOAD_Quiet)) {
      Asset->AddToRoot();
      Found = FStringTableRegistry::Get().FindStringTable(Id);
    }
  }
  return Found;
}

/** Per-table text cache: a widget asking again for the same key gets the same FText (no allocation); the FText of a
 *  string table entry re-resolves its display string itself after a language switch. */
TMap<FString, FText>& Cache(EUmTable Table) {
  static TMap<FString, FText> Caches[NumTables];
  return Caches[Index(Table)];
}

/** -1 not read yet, 0 off, 1 on (VS-7 SC-26: -S08Lang=pseudo). */
int32& PseudoState() {
  static int32 State = -1;
  return State;
}

void ClearCaches() {
  for (int32 I = 0; I < NumTables; ++I) Cache(static_cast<EUmTable>(I)).Reset();
}

struct FSupplementalRow {
  EUmTable Table;
  const TCHAR* Key;
  const TCHAR* En;
  const TCHAR* Ru;
};

// Keys not yet baked into binary .uasset StringTables (AUD-P0-27 / AUD-P1-34); mirrored in Content/Localization/Game/{en,ru}/Game.po.
const FSupplementalRow GSupplemental[] = {
    {EUmTable::Ms, TEXT("ms.begin.already"), TEXT("Maneuver already begun — Enter confirms"), TEXT("Манёвр уже начат — Enter подтверждает")},
    {EUmTable::Why, TEXT("why.place.not_adjacent"), TEXT("Choose an adjacent space"), TEXT("Выберите соседнюю клетку")},
    {EUmTable::Screens, TEXT("screens.sel.back.hero"), TEXT("‹ Hero"), TEXT("‹ Герой")},
    {EUmTable::Screens, TEXT("screens.sel.board.click"), TEXT("Click to pick this board"), TEXT("Нажмите, чтобы выбрать это поле")},
    {EUmTable::Screens, TEXT("screens.sel.board.host"), TEXT("The host picks the board"), TEXT("Поле выбирает хост")},
    {EUmTable::Screens, TEXT("screens.sel.board.pick"), TEXT("Pick the match board"), TEXT("Выберите поле партии")},
    {EUmTable::Screens, TEXT("screens.sel.board.title"), TEXT("CHOOSE THE BOARD"), TEXT("ВЫБОР ПОЛЯ")},
    {EUmTable::Screens, TEXT("screens.sel.chip.choosing"), TEXT("CHOOSING…"), TEXT("ВЫБИРАЕТ…")},
    {EUmTable::Screens, TEXT("screens.sel.chip.locked"), TEXT("LOCKED"), TEXT("ВЫБРАН")},
    {EUmTable::Screens, TEXT("screens.sel.chip.ready"), TEXT("READY"), TEXT("ГОТОВ")},
    {EUmTable::Screens, TEXT("screens.sel.deck"), TEXT("Deck · {n}"), TEXT("Колода · {n}")},
    {EUmTable::Screens, TEXT("screens.sel.hero.title"), TEXT("CHOOSE YOUR HERO"), TEXT("ВЫБОР ГЕРОЯ")},
    {EUmTable::Screens, TEXT("screens.sel.hint.ai"), TEXT("The AI picks at the start"), TEXT("ИИ выберет героя при старте")},
    {EUmTable::Screens, TEXT("screens.sel.hint.opp"), TEXT("The opponent is choosing…"), TEXT("Соперник выбирает…")},
    {EUmTable::Screens, TEXT("screens.sel.hint.pick"), TEXT("Pick a hero"), TEXT("Выберите героя")},
    {EUmTable::Screens, TEXT("screens.sel.hint.wait"), TEXT("Waiting for an opponent…"), TEXT("Ждём соперника…")},
    {EUmTable::Screens, TEXT("screens.sel.info.none"), TEXT("Hover a hero"), TEXT("Наведите на героя")},
    {EUmTable::Screens, TEXT("screens.sel.random.board"), TEXT("Random"), TEXT("Случайное")},
    {EUmTable::Screens, TEXT("screens.sel.random.hero"), TEXT("Random"), TEXT("Случайный")},
    {EUmTable::Screens, TEXT("screens.sel.step1"), TEXT("step 1 of 2"), TEXT("шаг 1 из 2")},
    {EUmTable::Screens, TEXT("screens.sel.step2"), TEXT("step 2 of 2"), TEXT("шаг 2 из 2")},
    {EUmTable::Screens, TEXT("screens.board.baskerville"), TEXT("Baskerville Manor"), TEXT("Поместье Баскервилей")},
    {EUmTable::Screens, TEXT("screens.board.sherwood"), TEXT("Sherwood Forest"), TEXT("Шервудский лес")},
    {EUmTable::Screens, TEXT("screens.board.soho"), TEXT("Soho"), TEXT("Сохо")},
    {EUmTable::Screens, TEXT("screens.lobby.mode.vs_ai"), TEXT("vs AI"), TEXT("Против ИИ")},
    {EUmTable::Screens, TEXT("screens.lobby.mode.2v2"), TEXT("2v2"), TEXT("2 на 2")},
    {EUmTable::Screens, TEXT("screens.lobby.mode.ffa"), TEXT("Free-for-all"), TEXT("Каждый за себя")},
    {EUmTable::Hud, TEXT("hud.pending.discard_boost"), TEXT("Choose cards to discard. Attack bonus +{n}"), TEXT("Выберите карты для сброса. Бонус к атаке +{n}")},
    {EUmTable::Hud, TEXT("hud.toast.option_rejected"), TEXT("Option rejected: {reason}"), TEXT("Вариант отклонён: {reason}")},
    {EUmTable::Hud, TEXT("hud.toast.pick_rejected"), TEXT("Choice rejected: {reason}"), TEXT("Выбор отклонён: {reason}")},
    {EUmTable::Screens, TEXT("settings.graphics.weather"), TEXT("Board weather"), TEXT("Погода на доске")},
    {EUmTable::Screens, TEXT("settings.graphics.weather.auto"), TEXT("Auto"), TEXT("Авто")},
    {EUmTable::Screens, TEXT("settings.graphics.weather.clear"), TEXT("Clear"), TEXT("Ясно")},
    {EUmTable::Screens, TEXT("settings.graphics.weather.off"), TEXT("Off"), TEXT("Выкл")},
    {EUmTable::Screens, TEXT("settings.graphics.weather.note"), TEXT("Auto: full map weather · Clear: light breeze only · Off: disabled"), TEXT("Авто: вся погода · Ясно: только лёгкий ветер · Выкл: без эффектов")},
    {EUmTable::Hud, TEXT("hud.pending.default_title"), TEXT("Effect choice"), TEXT("Выбор эффекта")},
    {EUmTable::Hud, TEXT("hud.pending.boost.prompt"), TEXT("You may BOOST this card."), TEXT("Вы можете УСИЛИТЬ эту карту.")},
    {EUmTable::Hud, TEXT("hud.pending.boost.attack"), TEXT("You may BOOST this attack."), TEXT("Вы можете УСИЛИТЬ эту атаку.")},
    {EUmTable::Hud, TEXT("hud.pending.boost.defense"), TEXT("You may BOOST this defense."), TEXT("Вы можете УСИЛИТЬ эту защиту.")},
};

bool IsUiRussian() {
  return FInternationalization::Get().GetCurrentLanguage()->GetTwoLetterISOLanguageName() != TEXT("en");
}

bool HasUnsupportedDisplayGlyph(const FString& Text) {
  for (const TCHAR Ch : Text) {
    const uint32 C = static_cast<uint32>(Ch);
    if (C == 0x2694u || C == 0xFE0Fu || C == 0xFE0Eu || C == 0x200Du ||
        (C >= 0xD800u && C <= 0xDFFFu) || C >= 0x10000u) {
      return true;
    }
  }
  return false;
}

const FSupplementalRow* FindSupplemental(EUmTable Table, const FString& Key) {
  for (const FSupplementalRow& Row : GSupplemental) {
    if (Row.Table == Table && Key.Equals(Row.Key, ESearchCase::CaseSensitive)) return &Row;
  }
  return nullptr;
}

bool HasInAssetTable(EUmTable Table, const FString& Key) {
  const FStringTableConstPtr Found = FindTable(Table);
  return Found.IsValid() && Found->FindEntry(Key).IsValid();
}
}  // namespace

bool IsPseudo() {
  int32& State = PseudoState();
  if (State < 0) {
    FString Lang;
    State = FParse::Value(FCommandLine::Get(), TEXT("S08Lang="), Lang) && Lang.TrimStartAndEnd().Equals(TEXT("pseudo"), ESearchCase::IgnoreCase) ? 1 : 0;
  }
  return State == 1;
}

FString GlamourName(const FString& Id, bool bRu) {
  if (!bRu) return Id;
  static const TMap<FString, FString> NamesRu = {
      {TEXT("greed"), TEXT("жадность")}, {TEXT("invisibility"), TEXT("невидимость")},
      {TEXT("jealousy"), TEXT("ревность")}, {TEXT("love"), TEXT("любовь")},
      {TEXT("rhyme"), TEXT("рифма")}, {TEXT("sleep"), TEXT("сон")},
  };
  if (const FString* Name = NamesRu.Find(Id)) return *Name;
  return Id;
}

FString HeroStatusText(const FString& Raw, bool bRu) {
  FString Status = Raw;
  if (Status.RemoveFromStart(TEXT("verse-"))) {
    return FString::Printf(TEXT("%s %s/10"), bRu ? TEXT("Строка") : TEXT("Line"), *Status);
  }
  if (Status.RemoveFromStart(TEXT("brew-"))) {
    if (bRu) {
      Status.ReplaceInline(TEXT("bat"), TEXT("мышь"));
      Status.ReplaceInline(TEXT("lizard"), TEXT("ящерица"));
      Status.ReplaceInline(TEXT("snake"), TEXT("змея"));
    }
    return (bRu ? TEXT("Котёл ") : TEXT("Brew ")) +
           (Status.IsEmpty() ? FString(TEXT("—")) : Status.Replace(TEXT(","), TEXT(", ")));
  }
  if (Status.RemoveFromStart(TEXT("glamour-"))) {
    return (bRu ? TEXT("Гламур · ") : TEXT("Glamour · ")) + GlamourName(Status, bRu);
  }
  if (Status.RemoveFromStart(TEXT("RAGE "))) {
    return (bRu ? TEXT("Ярость ") : TEXT("Rage ")) + Status;
  }
  if (Status.RemoveFromStart(TEXT("DOUBLOONS "))) {
    return (bRu ? TEXT("Дублоны ") : TEXT("Doubloons ")) + Status;
  }
  if (Status.RemoveFromStart(TEXT("COILS "))) {
    return (bRu ? TEXT("Катушки ") : TEXT("Coils ")) + Status;
  }
  if (Status.RemoveFromStart(TEXT("BASKET "))) {
    const FString Sym = Status.TrimStartAndEnd().ToUpper();
    FString Label = Status;
    if (Sym == TEXT("WILD")) Label = bRu ? TEXT("универсал") : TEXT("Wild");
    else if (Sym == TEXT("PELT")) Label = bRu ? TEXT("шкура") : TEXT("Pelt");
    else if (Sym == TEXT("WOLFSBANE")) Label = bRu ? TEXT("волчий корень") : TEXT("Wolfsbane");
    else if (Sym == TEXT("KNIFE")) Label = bRu ? TEXT("нож") : TEXT("Knife");
    return (bRu ? TEXT("Корзина: ") : TEXT("Basket: ")) + Label;
  }
  if (Status.Equals(TEXT("HYPNORAY BLASTER"), ESearchCase::IgnoreCase)) {
    return bRu ? TEXT("Гипнолучевой бластер") : TEXT("Hypnoray Blaster");
  }
  if (Status.Equals(TEXT("ULTRABIOTIC TONIC"), ESearchCase::IgnoreCase)) {
    return bRu ? TEXT("Ультрабиотический тоник") : TEXT("Ultrabiotic Tonic");
  }
  if (Status.Equals(TEXT("BIG"), ESearchCase::IgnoreCase)) return bRu ? TEXT("Большая") : TEXT("Big");
  if (Status.Equals(TEXT("SMALL"), ESearchCase::IgnoreCase)) return bRu ? TEXT("Маленькая") : TEXT("Small");
  if (Status.Equals(TEXT("FLOAT"), ESearchCase::IgnoreCase)) return bRu ? TEXT("Порхай") : TEXT("Float");
  if (Status.Equals(TEXT("STING"), ESearchCase::IgnoreCase)) return bRu ? TEXT("Жаль") : TEXT("Sting");
  return Raw;
}

FString SanitizeDisplayGlyphs(const FString& Text, bool bRu) {
  if (Text.IsEmpty() || !HasUnsupportedDisplayGlyph(Text)) return Text;
  FString Out;
  Out.Reserve(Text.Len() + 16);
  const int32 Len = Text.Len();
  auto SkipVariationSelectors = [&Text, Len](int32& Index) {
    while (Index + 1 < Len) {
      const uint32 Next = static_cast<uint32>(Text[Index + 1]);
      if (Next == 0xFE0Fu || Next == 0xFE0Eu) {
        ++Index;
      } else {
        break;
      }
    }
  };
  for (int32 I = 0; I < Len; ++I) {
    const uint32 C = static_cast<uint32>(Text[I]);
    uint32 CodePoint = C;
    if (C >= 0xD800u && C <= 0xDBFFu && I + 1 < Len) {
      const uint32 Low = static_cast<uint32>(Text[I + 1]);
      if (Low >= 0xDC00u && Low <= 0xDFFFu) {
        CodePoint = 0x10000u + (((C - 0xD800u) << 10) | (Low - 0xDC00u));
        ++I;
      } else {
        continue;
      }
    } else if (C >= 0xD800u && C <= 0xDFFFu) {
      continue;
    }
    if (CodePoint == 0x1F43Au) {  // 🐺 Wolf / Pelt
      SkipVariationSelectors(I);
      Out += bRu ? TEXT("[Шкура]") : TEXT("[Pelt]");
    } else if (CodePoint == 0x1F339u) {  // 🌹 Rose / Wolfsbane
      SkipVariationSelectors(I);
      Out += bRu ? TEXT("[Аконит]") : TEXT("[Wolfsbane]");
    } else if (CodePoint == 0x2694u) {  // ⚔ / ⚔️ Crossed Swords / Knife
      SkipVariationSelectors(I);
      Out += bRu ? TEXT("[Нож]") : TEXT("[Knife]");
    } else if (CodePoint == 0x1F31Fu) {  // 🌟 Wild Basket
      SkipVariationSelectors(I);
      Out += bRu ? TEXT("[Корзинка]") : TEXT("[Wild]");
    } else if (CodePoint == 0x1FA99u) {  // 🪙 Doubloon
      SkipVariationSelectors(I);
      Out += bRu ? TEXT("[Дублон]") : TEXT("[Doubloon]");
    } else if (CodePoint == 0xFE0Fu || CodePoint == 0xFE0Eu || CodePoint == 0x200Du) {
      continue;
    } else if (CodePoint >= 0x10000u) {
      // Strip any other unsupported SMP glyph so Slate never emits missing-glyph warnings.
      SkipVariationSelectors(I);
      if (Out.EndsWith(TEXT(" ")) && I + 1 < Len && Text[I + 1] == TEXT(' ')) {
        ++I;
      }
      continue;
    } else {
      Out.AppendChar(static_cast<TCHAR>(CodePoint));
    }
  }
  return Out;
}

FString SanitizeDisplayGlyphs(const FString& Text) { return SanitizeDisplayGlyphs(Text, IsUiRussian()); }

FText SanitizeDisplayGlyphs(const FText& Text) {
  if (Text.IsEmpty()) return Text;
  const FString Raw = Text.ToString();
  if (!HasUnsupportedDisplayGlyph(Raw)) return Text;
  return FText::AsCultureInvariant(SanitizeDisplayGlyphs(Raw, IsUiRussian()));
}

FString Pseudo(const FString& Text) {
  // ВР-VS5-SC26-03 in the engine (ВР-VS7-45): "~" is about as wide as an average letter of Roboto, the brackets add the rest
  const int32 K = FMath::Max(1, FMath::CeilToInt(0.3f * Text.Len()));
  return TEXT("[") + Text + FString::ChrN(K, TEXT('~')) + TEXT("]");
}

void SetPseudoForTest(bool bOn) {
  PseudoState() = bOn ? 1 : 0;
  ClearCaches();
}

FName TableId(EUmTable Table) { return FName(GPaths[Index(Table)]); }

bool Preload() {
  bool bAll = true;
  for (int32 I = 0; I < NumTables; ++I) {
    if (!FindTable(static_cast<EUmTable>(I)).IsValid()) {
      UE_LOG(LogUmText, Warning, TEXT("UMTEXT table %s not found"), GPaths[I]);
      bAll = false;
    }
  }
  return bAll;
}

bool Has(EUmTable Table, const FString& Key) {
  return HasInAssetTable(Table, Key) || FindSupplemental(Table, Key) != nullptr;
}

FText Get(EUmTable Table, const FString& Key) {
  if (HasInAssetTable(Table, Key)) {
    TMap<FString, FText>& Texts = Cache(Table);
    if (const FText* Hit = Texts.Find(Key)) return *Hit;
    FText Text = FText::FromStringTable(TableId(Table), Key);
    if (IsPseudo()) Text = FText::AsCultureInvariant(Pseudo(Text.ToString()));  // a check flag: frozen at the start culture
    Texts.Add(Key, Text);
    return Text;
  }
  if (const FSupplementalRow* Row = FindSupplemental(Table, Key)) {
    const bool bEn = FInternationalization::Get().GetCurrentLanguage()->GetTwoLetterISOLanguageName() == TEXT("en");
    const FString Raw(bEn ? Row->En : Row->Ru);
    return FText::AsCultureInvariant(IsPseudo() ? Pseudo(Raw) : Raw);
  }
  TMap<FString, FText>& Texts = Cache(Table);
  if (const FText* Hit = Texts.Find(Key)) return *Hit;
  UE_LOG(LogUmText, Warning, TEXT("UMTEXT missing key '%s' in %s"), *Key, *TableId(Table).ToString());
  const FText Missing = FText::AsCultureInvariant(TEXT("?") + Key);  // visible defect, never silent English
  Texts.Add(Key, Missing);
  return Missing;
}

FText Format(EUmTable Table, const FString& Key, const FFormatNamedArguments& Args) {
  FText Out = FText::Format(FTextFormat(Get(Table, Key)), Args);
  const bool bRu = IsUiRussian();
  FString Str = Out.ToString();
  bool bModified = false;

  // BUG-LIVE-05: ms.pending.move in the baked string table omits the space unit («переместите до 2» -> «переместите до 2 ячеек»).
  if (Table == EUmTable::Ms && Key == TEXT("ms.pending.move") && !IsPseudo()) {
    if (const FFormatArgumentValue* NArg = Args.Find(TEXT("n"))) {
      int32 N = 0;
      bool bHasN = false;
      if (NArg->GetType() == EFormatArgumentType::Int) {
        N = static_cast<int32>(NArg->GetIntValue());
        bHasN = true;
      } else if (NArg->GetType() == EFormatArgumentType::UInt) {
        N = static_cast<int32>(NArg->GetUIntValue());
        bHasN = true;
      } else if (NArg->GetType() == EFormatArgumentType::Text) {
        const FString NStr = NArg->GetTextValue().ToString().TrimStartAndEnd();
        if (NStr.IsNumeric()) {
          N = FCString::Atoi(*NStr);
          bHasN = true;
        }
      }
      if (bHasN) {
        const int32 AbsN = FMath::Abs(N);
        if (bRu) {
          if (!Str.Contains(TEXT("яче")) && !Str.Contains(TEXT("клет"))) {
            Str += (AbsN % 10 == 1 && AbsN % 100 != 11) ? TEXT(" ячейки") : TEXT(" ячеек");
            bModified = true;
          }
        } else if (!Str.Contains(TEXT("space"), ESearchCase::IgnoreCase)) {
          Str += (AbsN == 1) ? TEXT(" space") : TEXT(" spaces");
          bModified = true;
        }
      }
    }
  }

  // BUG-LIVE-04: centrally sanitize unsupported SMP/emoji glyphs in formatted HUD text.
  if (HasUnsupportedDisplayGlyph(Str)) {
    Str = SanitizeDisplayGlyphs(Str, bRu);
    bModified = true;
  }
  return bModified ? FText::AsCultureInvariant(Str) : Out;
}

bool SetUiLanguage(const FString& Culture) {
  const bool bOk = FInternationalization::Get().SetCurrentCulture(Culture);
  ClearCaches();
  return bOk;
}

TArray<FString> Keys(EUmTable Table) {
  TArray<FString> Out;
  if (const FStringTableConstPtr Found = FindTable(Table)) {
    Found->EnumerateSourceStrings([&Out](const FString& Key, const FString&) {
      Out.Add(Key);
      return true;
    });
  }
  return Out;
}
}  // namespace UmText
