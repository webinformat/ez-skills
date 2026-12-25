# Romanian rules

What `review-text` checks in Romanian text, on top of
[ai-wording.md](ai-wording.md). Sources are the short names in brackets, listed
at the end.

## Contents

- 1 to 3: **Mistakes** (letters and signs, grammar, wrong meaning)
- 4: **Translated wording**, listed under **AI wording**
- 5: **Romanian AI phrases**, listed under **AI wording**
- 6: What is not a mistake

## 1. Letters and signs

1. **Missing diacritics** — `si`, `asa`, `tara` in a text that uses them
   elsewhere: one finding per passage. A text written without diacritics
   throughout gets **one** finding for the whole text ("the text has no
   diacritics; add them?"), never one per word, and the rest of the review
   reads it as if they were there. A message for someone (chat, email, ticket
   reply) gets no finding when the plain letters setting is `true` (SKILL.md
   § Settings), or the user or their instructions want plain letters in
   messages; its fixes and rewrite then stay without diacritics.
2. **Comma below, not cedilla** — `ș` U+0219 and `ț` U+021B, never `ş` U+015F
   and `ţ` U+0163. They look alike: check a file by searching for the
   characters. One finding for the whole text. [DIA, DOOM]
3. **Quotation marks** — „text”, and «text» inside them: „a zis «da» și a
   plecat”. Not “text”, not "text" (straight marks stay in code). One finding
   for the whole text. [MS p. 41, IND8]
4. **Dashes** — a pause is – with a space on each side, not a hyphen; the long
   dash — is rare in Romanian text, and repeated long dashes are pattern 8, not
   a mistake. A line of dialogue starts with a dash.
   [MS pp. 39–40, IND9]
5. **No comma before „și”** in a plain list: „mere, prune și cireșe”. The comma
   is right when „și” repeats, when it means „iar”, after an inserted phrase
   and before „precum și”. [DX, WP]
6. **Numbers** — decimal comma and a full stop for thousands: „3,14”,
   „1.000”. [MS pp. 20, 44; WP]
7. **Capitals** — only the first word of a title: „Vânătorul de cerbi”.
   Months, days, languages and nationalities are lower case: „12 decembrie”,
   „în spaniolă”. [MS p. 26, DOOM, WP]

## 2. Grammar

| Wrong | Right | Source |
| --- | --- | --- |
| „Cartea care am citit-o” | „Cartea pe care am citit-o” | MS p. 35, D24 |
| „Am decât trei lei” | „Am doar trei lei” or „Nu am decât trei lei” | RC, D24 |
| „vroiam” | „voiam” (or „vream”) | D24, RC |
| „Lucrez ca și profesor” | „Lucrez ca profesor” | RC |
| „datorită accidentului” for something bad | „din cauza accidentului” | D24 |
| „mi-ar place” | „mi-ar plăcea” | D24, RC |
| „la maxim”, „minim un kilometru” | „la maximum”, „minimum un kilometru” | 101 pp. 29–30 |
| „N-a venit nici un elev” | „N-a venit niciun elev” | DOOM |
| „Copii au plecat” (the children) | „Copiii au plecat” | DOOM |

## 3. Wrong meaning

- „eventual” means "possibly". For "in the end" it is „în cele din urmă”. [TZ]
- „a adresa o problemă” for solving or treating one → „a rezolva”, „a trata”.
  [101 pp. 41–42]
- „a aplica pentru un job” → „a-și depune candidatura”, „a candida”. [TZ, DXW]
- „a face sens” → „a avea sens”. [TZ]

## 4. Translated wording

Words set in an English order. Listed when a natural form says the same; one
finding for the same phrase repeated.

| Sounds translated | Natural | Source |
| --- | --- | --- |
| „Crăciunul este despre dorințe împlinite” | „Crăciunul înseamnă dorințe împlinite” | ZF |
| „Salvați modificările dvs.” | „Salvați modificările” | MS p. 24 |
| „Dvs. trebuie să actualizați”, „Eu nu accept” | „Trebuie să actualizați”, „Nu accept” | MS p. 36 |
| „a fost actualizat cu succes” | „a fost actualizat” | MS p. 9 |
| „aveți posibilitatea să alegeți” | „puteți alege” | MS pp. 9, 43 |
| „asigurați-vă că ați salvat” | „nu uitați să salvați” | MS p. 8 |
| „În cazul în care aveți nelămuriri, vă rugăm să…” | „Pentru nelămuriri, contactați-ne…” | MS p. 43 |
| „vă rugăm să găsiți atașat” | „vă trimit atașat” | ZC |
| „persoanele în grup” | „persoanele din grup” | MS p. 34 |
| „o locație liniștită” for a place | „un loc liniștit” | 101 p. 41, ZC |
| „un ghid dedicat părinților” | „un ghid pentru părinți” | 101 p. 42 |
| „a se focusa”, „a impacta” | „a se concentra”, „a afecta” | 101 p. 37, DXW |
| „acceptanță”, „capabilitate”, „problematică” | „acceptare”, „capacitate”, „problemă” | 101 p. 41 |
| „a face diferența” | „a conta” | DXW |

An idiom translated word for word is listed too: „luați o gură de aer cu
fotografii” for "breathtaking photos". [MS p. 11]

## 5. Romanian AI phrases

Documented in Romanian:

1. „Nu e X. E Y.” and „nu este doar X, ci (și) Y” — „Nu e un ceas… E un
   subiect de conversație”, „nu este doar o rețetă, ci un simbol”. Pattern 1.
   [TVR, PT, JN]
2. Inflated pairs — „subtil, dar puternic”, „profund transformator”.
   Pattern 13. [PT, TVR]
3. The long dash again and again. Pattern 8. [TVR]

One of these does not prove anything about who wrote the text: the finding is
the empty phrase.

Romanian forms of the patterns in `ai-wording.md`. No Romanian source lists
them, so each is judged only by its pattern, with the same "leave" cases:

| Pattern | Romanian forms |
| --- | --- |
| 2, 3 | „Asta contează cu adevărat”, „În esență…”, „timpul stă pe loc” |
| 4 | „Suntem încântați să vă anunțăm”, „Haideți să descoperim”, „Iată ce trebuie să știți”, „Partea cea mai bună?” |
| 6 | „savoare, autenticitate și emoție”, „căldură, liniște și bucurie” |
| 12 | clusters of „esențial”, „crucial”, „vibrant”, „inedit”, „a explora”, „a îmbrățișa”, „o călătorie” (not a trip) |
| 13 | „în era digitală”, „într-o lume în continuă schimbare”, „un nou capitol” |
| 15 | „…, subliniind angajamentul nostru”, „…, reflectând grija pentru detalii” |
| 16 | „în inima orașului”, „oază de liniște”, „o experiență de neuitat” |
| 17 | „experții sunt de acord”, „studiile arată” |
| 18 | „reprezintă”, „se constituie ca”, for a plain „este” |
| 22 | „Sper că vă este de folos”, „Spuneți-mi dacă doriți o variantă mai scurtă” |
| 25 | „Este important de menționat că”, „În concluzie”, when nothing new follows |

A wish or a greeting uses warm set phrases: „sărbători cu bucurie”,
„căldură în suflet” are left alone unless they pile up and say nothing.

## 6. Not a mistake

- „a realiza” for "to understand" is in the dictionaries
  ([dexonline](https://dexonline.ro/definitie/realiza)).
- „locație”, „dedicat” and „eventual” are wrong only in the meanings above.
- „nu… decât” with the negation is right.
- „sunt” and „sînt”, „î” and „â” inside words: an older or a house spelling
  used throughout the text is left alone; mixed in one text, it is one finding.
- «text» as the main quotation marks, used throughout. [IND8]

## Sources

- DIA — [diacritice.ro, ș și ț cu virgulă](https://diacritice.ro/ghiduri/s-si-t-cu-virgula)
- DOOM — [DOOM3, introductory study](https://doom.lingv.ro/studiu_introductiv_complet), Institute of Linguistics, 2021
- MS — [Microsoft Romanian Style Guide](https://aka.ms/romanian-styleguide)
- 101 — Dragomirescu and Nicolae, [101 greșeli de lexic și de semantică](https://humanitas.ro/assets/media/101-greseli-de-lexic-si-de-semantica.pdf) (excerpt), Humanitas, 2011
- IND8, IND9 — Îndreptarul ortografic, 5th edition: [quotation marks](https://wiki.dexonline.ro/wiki/Articol/%C3%8Endreptarul_ortografic,_edi%C8%9Bia_a_V-a/Punctua%C8%9Bia/08._Semnele_cit%C4%83rii_%28ghilimelele%29), [dashes](https://wiki.dexonline.ro/wiki/Articol/%C3%8Endreptarul_ortografic,_edi%C8%9Bia_a_V-a/Punctua%C8%9Bia/09._Linia_de_dialog_%C8%99i_de_pauz%C4%83)
- DX — [didaxis.ro, the comma](https://didaxis.ro/limba-romana/ortografie/virgula/)
- WP — [Romanian Wikipedia, common translation mistakes](https://ro.wikipedia.org/wiki/Ajutor:Gre%C8%99eli_frecvente_%C3%AEn_traducerile_din_englez%C4%83)
- DXW — [dexonline wiki, wrong calques](https://wiki.dexonline.ro/wiki/Articol/Diverse/Calcuri_gre%C8%99ite)
- TZ — [thesis summary on calques](https://www.upit.ro/_document/311060/rezumat.pdf), 2025
- ZF — Rodica Zafiu, [„Este despre tine”](https://dilemaveche.ro/sectiune/editoriale-si-opinii/pe-ce-lume-traim/este-despre-tine-632804.html), 2021
- ZC — [Rodica Zafiu on office Romanian](https://www.revistacariere.ro/noutati/on-the-job/ce-limba-se-vorbeste-in-corporatii), 2010
- D24 — [Digi24, frequent grammar mistakes](https://www.digi24.ro/stiri/actualitate/educatie/cele-mai-frecvente-greseli-gramaticale-intalnite-in-limba-romana-cand-se-foloseste-decat-sau-doar-e-corect-voiam-sau-vroiam-3167291), 2025
- RC — [Radio Cluj, ten frequent mistakes](https://www.radiocluj.ro/2026/08/31/top-10-cele-mai-frecvente-greseli-gramaticale-facute-de-romani/), 2026
- PT — [Playtech, „Nu e X, e Y”](https://playtech.ro/2026/nu-e-x-e-y-expresia-care-tradeaza-textele-scrise-cu-ai-si-a-ajuns-peste-tot-pe-internet/), 2026
- TVR — [TVR Info on ChatGPT's Romanian](https://tvrinfo.ro/ticul-stilistic-omniprezent-care-ne-enerveaza-la-chat-gpt-cum-poti-identifica-un-text-scris-de-inteligenta-artificiala/), 2026
- JN — [Jurnalul, „nu este X, ci Y”](https://jurnalul.ro/it/tehnica/chatgpt-tic-limbaj-nu-este-x-ci-y-1038862.html), 2026
