# Озвучка 18 героев выпущенного ростера (ElevenLabs `eleven_v4`)

Сводный отчёт по генерации, мастерингу, верификации и импорту в UE5 всех 18 недостающих героев ростера (`18 × 42 = 756` моно-файлов `48 kHz / 16-bit PCM` с EN/RU субтитрами), закрывающих покрытие озвучкой ростера до `32/32` (`1 361` строка в `S08VoLinesData.inl`).

## Параметры пайплайна

- **Сервис и модель:** ElevenLabs API (`eleven_v4`, прямой lossless-вывод `pcm_48000`, условия использования: https://elevenlabs.io/terms-of-use).
- **Инструменты:** [`tools/audio/elevenlabs_vo.py`](../../../../tools/audio/elevenlabs_vo.py), [`tools/audio/elevenlabs_cast.json`](../../../../tools/audio/elevenlabs_cast.json), [`tools/audio/ue_import_audio.py`](../../../../tools/audio/ue_import_audio.py), [`tools/audio/ue_verify_audio.py`](../../../../tools/audio/ue_verify_audio.py).
- **Сведение и контроль:** обрезка пауз (`vo_process`), фильтр ВЧ 80 Гц, компрессия, итеративная нормализация к `-19.0 LUFS-I` с lookahead-лимитером `-3.5 dBTP` (гарантия `TP <= -3.0 dBTP`), автоматическая проверка речи локальной моделью `facebook/wav2vec2-base-960h` с авто-перезаписью дефектов и проверкой бессловесных реакций на отсутствие паразитных слов.
- **Сводные метрики (756/756 клипов):**
  - Уникальных ID: `756/756`, уникальных PCM SHA-256: `756/756`.
  - Уникальных голосовых ролей и `voice_id`: `19/19` (`DRJEKYLL` и `MRHYDE` разделены на 23 + 19 реплик с разными голосами).
  - Речевых клипов: `684`, бессловесных реакций: `72`.
  - Wav2Vec2 `scriptSimilarity`: медиана `1.0000`, `683/684 >= 0.88` (единственная реплика ниже `0.88` — `BRUCELEE-CARD-JKD-02` = `0.7917` из-за транскрипции «Jeet Kune Do» в `wav2vec2-base-960h`).
  - Громкость: `-19.7 .. -18.9 LUFS-I`, максимальный true peak: `-3.0 dBTP`.
  - Все `756/756` SoundWave загружены в UE5, `importedSeconds` совпадают с длительностью WAV (0 расхождений), `0` отсутствующих `.uasset`.
  - Расход подписки ElevenLabs Creator: `~27 911 / 131 000` кредитов (`~21.3%`).

## Партии и голоса

| Партия | Герои | Клипы | Голоса (`elevenlabs_cast.json`) | Сценарий и отчёт |
| --- | --- | ---: | --- | --- |
| 1 | Blackbeard, Pandora | 84 | Captain Blackbeard (`6VgigPFWF0sNZy1BthVg`), Arabella (`Z3R5wn05IrDiVCyEkUrK`) | [voice-script.tsv](../2026-11-29-blackbeard-pandora/voice-script.tsv) · [voice-production.json](../2026-11-29-blackbeard-pandora/voice-production.json) |
| 2 | Nikola Tesla, Golden Bat | 84 | Viktor (`Xh5OictnmgRO4dff7pLm`), Matthew Schmitz (`bwCXcoVxWNYMlC6Esa8u`) | [tesla-goldenbat-script.tsv](tesla-goldenbat-script.tsv) · [tesla-goldenbat-production.json](tesla-goldenbat-production.json) |
| 3 | Harry Houdini, The Genie, Sun Wukong | 126 | Chris (`Hsmirri4X6khvaZNtgT5`), Pharaoh (`6cQk8ev1tWWjRhE1DpR8`), Kai (`S0ypc51SmsvcKXTWvjqJ`) | [houdini-genie-wukong-script.tsv](houdini-genie-wukong-script.tsv) · [houdini-genie-wukong-production.json](houdini-genie-wukong-production.json) |
| 4 | Jekyll & Hyde (`DRJEKYLL` 23 + `MRHYDE` 19), Yennenga, Bloody Mary | 126 | Lex (`zVEeCjaqbVNAOw2IcbnA`), Dante (`wXvR48IpOq9HACltTmt7`), Ira Queen (`8B4Pfz8BwZh0sAFOespj`), Veda Sky (`1rnYMVDXZksVr6x7pZPX`) | [jekyll-yennenga-mary-script.tsv](jekyll-yennenga-mary-script.tsv) · [jekyll-yennenga-mary-production.json](jekyll-yennenga-mary-production.json) |
| 5 | Achilles, Beowulf, Little Red, Robin Hood | 168 | Clive (`dnHIANkC4u76O6OE22jT`), Viking Bjorn (`ljo9gAlSqKOvF6D8sOsX`), Ivy (`i4CzbCVWoqvD0P1QJCUL`), Miles (`uk7wwhXdWYHKKZ8KTCVw`) | [achilles-beowulf-red-robin-script.tsv](achilles-beowulf-red-robin-script.tsv) · [achilles-beowulf-red-robin-production.json](achilles-beowulf-red-robin-production.json) |
| 6 | Bruce Lee, Muhammad Ali, Sherlock Holmes, Sinbad | 168 | Louis (`rOVKXrU0YcQMzmTNwaDq`), Jon Paul (`rdDUoCO1RjwdMmNjmhHV`), Dan (`Ioq2c1GJee5RyqeoBIH3`), Mekawy (`uEs4hyGRdNLLJMFsxCkz`) | [bruce-ali-sherlock-sinbad-script.tsv](bruce-ali-sherlock-sinbad-script.tsv) · [bruce-ali-sherlock-sinbad-production.json](bruce-ali-sherlock-sinbad-production.json) |
