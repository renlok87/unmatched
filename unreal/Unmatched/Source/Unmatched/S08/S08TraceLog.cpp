#include "S08TraceLog.h"
#include "Containers/StringConv.h"
#include "GenericPlatform/GenericPlatformFile.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformFileManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

namespace {
#if !UE_BUILD_SHIPPING
// AUD-P1-24 / AUD-P2-14: persistent shared-read handles instead of open/write/close per trace line.
// BUG-LIVE-09: buffer OS Flush(false) to 250 ms intervals (flushing immediately on errors/critical markers/Close)
// so active combat bursts (~190 lines/s) do not stall the Game Thread on synchronous per-line flushes.
constexpr double GTraceFlushIntervalSeconds = 0.25;
TUniquePtr<IFileHandle> GTraceHandle;
TUniquePtr<IFileHandle> GTeeHandle;
double GLastTraceFlushS = 0.0;
double GLastTeeFlushS = 0.0;

bool WriteUtf8Line(TUniquePtr<IFileHandle>& Handle, const FString& TargetPath, const FString& Payload,
                   bool bForceFlush, double& InOutLastFlushS) {
  if (TargetPath.IsEmpty() || Payload.IsEmpty()) return true;
  if (!Handle.IsValid()) {
    Handle.Reset(FPlatformFileManager::Get().GetPlatformFile().OpenWrite(*TargetPath, /*bAppend=*/true,
                                                                         /*bAllowRead=*/true));
  }
  if (!Handle.IsValid()) return false;
  const FTCHARToUTF8 Utf8(*Payload);
  const bool bWritten = Utf8.Length() == 0 ||
                        Handle->Write(reinterpret_cast<const uint8*>(Utf8.Get()), Utf8.Length());
  if (!bWritten) {
    Handle.Reset();
    return false;
  }
  const double NowS = FPlatformTime::Seconds();
  if (bForceFlush || (NowS - InOutLastFlushS) >= GTraceFlushIntervalSeconds) {
    Handle->Flush(false);
    InOutLastFlushS = NowS;
  }
  return true;
}
#endif  // !UE_BUILD_SHIPPING
}  // namespace

FString FS08Trace::Path;
bool FS08Trace::bOpen = false;
bool FS08Trace::bJournal = false;
TArray<FString> FS08Trace::Journal;
FString FS08Trace::TeePath;
FString FS08Trace::Unwritten;

void FS08Trace::Open() {
#if UE_BUILD_SHIPPING
  // AUD-P1-17: disable -S08Trace file output in Shipping builds.
  return;
#else
  if (bOpen) return;
  FString Override;
  if (FParse::Value(FCommandLine::Get(), TEXT("S08Trace="), Override) && !Override.IsEmpty()) {
    Path = Override;
  } else {
    Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("S08"),
                           FString::Printf(TEXT("trace-%s.log"),
                                           *FDateTime::Now().ToString()));
  }
  IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path), true);
  GTraceHandle.Reset(FPlatformFileManager::Get().GetPlatformFile().OpenWrite(*Path, /*bAppend=*/true,
                                                                             /*bAllowRead=*/true));
  bOpen = true;
  Write(TEXT("--- S08 trace open ") + FDateTime::UtcNow().ToString() + TEXT(" ---"));
#endif  // UE_BUILD_SHIPPING
}

FString FS08Trace::Stamp(const FString& Line) { return FDateTime::UtcNow().ToString() + TEXT(" ") + Line; }

bool FS08Trace::IsCriticalLine(const FString& Line) {
  return Line.StartsWith(TEXT("--- S08 trace")) ||
         Line.Contains(TEXT("failed"), ESearchCase::IgnoreCase) ||
         Line.Contains(TEXT("error"), ESearchCase::IgnoreCase) ||
         Line.Contains(TEXT("reject"), ESearchCase::IgnoreCase) ||
         Line.StartsWith(TEXT("SHOT captured")) ||
         Line.StartsWith(TEXT("SHOT saved")) ||
         Line.StartsWith(TEXT("WEATHER-SWEEP done")) ||
         Line.StartsWith(TEXT("WEATHER-SWEEP stopped")) ||
         Line.StartsWith(TEXT("AUDIO-REC stop")) ||
         Line.StartsWith(TEXT("RESULT ")) ||
         Line.Contains(TEXT("GAME_OVER"));
}

void FS08Trace::Write(const FString& Line) {
#if UE_BUILD_SHIPPING
  (void)Line;
  return;
#else
  if (!bOpen) return;
  // Defense in depth: never persist anything that smells like credentials.
  static const TArray<FString> SecretMarkers = {TEXT("Bearer "), TEXT("accessToken"),
                                                TEXT("refreshToken"), TEXT("password=")};
  for (const FString& Marker : SecretMarkers) {
    if (Line.Contains(Marker)) return;
  }
  const FString Stamped = Stamp(Line);
  const bool bForceFlush = IsCriticalLine(Line);
  // DE-031 / AUD-P1-24: keep a persistent FILE_SHARE_READ handle open so live watchdogs can read without lock
  // contention and we avoid open/write/close syscall churn on the game thread every line.
  Unwritten += Stamped + LINE_TERMINATOR;
  if (WriteUtf8Line(GTraceHandle, Path, Unwritten, bForceFlush, GLastTraceFlushS)) {
    Unwritten.Reset();
  } else if (Unwritten.Len() > 8 * 1024 * 1024) {
    Unwritten.Reset();  // the file stays unwritable: bound the memory, the trace has a gap
  }
  if (bJournal) Journal.Add(Stamped);
  if (!TeePath.IsEmpty()) {
    WriteUtf8Line(GTeeHandle, TeePath, Stamped + LINE_TERMINATOR, bForceFlush, GLastTeeFlushS);
  }
#endif  // UE_BUILD_SHIPPING
}

void FS08Trace::Flush() {
#if !UE_BUILD_SHIPPING
  const double NowS = FPlatformTime::Seconds();
  if (GTraceHandle.IsValid()) {
    GTraceHandle->Flush(false);
    GLastTraceFlushS = NowS;
  }
  if (GTeeHandle.IsValid()) {
    GTeeHandle->Flush(false);
    GLastTeeFlushS = NowS;
  }
#endif
}

void FS08Trace::Close() {
#if !UE_BUILD_SHIPPING
  if (bOpen) {
    Write(TEXT("--- S08 trace close ---"));
  }
  if (GTraceHandle.IsValid()) {
    GTraceHandle->Flush(false);
    GTraceHandle.Reset();
  }
  if (GTeeHandle.IsValid()) {
    GTeeHandle->Flush(false);
    GTeeHandle.Reset();
  }
#endif
  bOpen = false;
  bJournal = false;
  Journal.Empty();
  TeePath.Reset();
  Unwritten.Reset();
  Path.Reset();
}

void FS08Trace::SetJournal(bool bOn) {
  bJournal = bOn;
  if (!bOn) Journal.Empty();
}

TArray<FString> FS08Trace::JournalSlice(int32 From, int32 To) {
  TArray<FString> Out;
  From = FMath::Clamp(From, 0, Journal.Num());
  To = FMath::Clamp(To, From, Journal.Num());
  for (int32 I = From; I < To; ++I) Out.Add(Journal[I]);
  return Out;
}

void FS08Trace::TruncateJournal(int32 Num) {
  if (Num >= 0 && Num < Journal.Num()) Journal.SetNum(Num);
}

void FS08Trace::SetTee(const FString& InPath) {
#if !UE_BUILD_SHIPPING
  if (GTeeHandle.IsValid()) {
    GTeeHandle->Flush(false);
    GTeeHandle.Reset();
  }
#endif
  TeePath = InPath;
#if !UE_BUILD_SHIPPING
  if (!TeePath.IsEmpty()) IFileManager::Get().MakeDirectory(*FPaths::GetPath(TeePath), true);
#endif
}

void FS08Trace::ClearTee() {
#if !UE_BUILD_SHIPPING
  if (GTeeHandle.IsValid()) {
    GTeeHandle->Flush(false);
    GTeeHandle.Reset();
  }
#endif
  TeePath.Reset();
}

void FS08Trace::WriteTeeRaw(const TArray<FString>& Lines) {
#if UE_BUILD_SHIPPING
  (void)Lines;
  return;
#else
  if (TeePath.IsEmpty() || Lines.IsEmpty()) return;
  FString Text;
  for (const FString& Line : Lines) Text += Line + LINE_TERMINATOR;
  WriteUtf8Line(GTeeHandle, TeePath, Text, /*bForceFlush=*/true, GLastTeeFlushS);
#endif
}
