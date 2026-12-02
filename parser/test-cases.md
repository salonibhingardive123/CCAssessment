# Test cases: parser

Source: parser/spec.md. Pure function tests, inline text fixtures. Priority: P1 = must, P2 = should.

## 1. Metadata extraction

| ID | Input | Expected | Pri |
|---|---|---|---|
| PA-M01 | `# Meeting: Sprint Review` + `Date: 2026-09-01` + `Attendees: A B, C D` | title, `date_text="2026-09-01"`, 2 attendees, `attendees_present=true` | P1 |
| PA-M02 | `Date: 9 September 2026` | `date_text` verbatim | P1 |
| PA-M03 | `Date: Monday, 14 September 2026` | verbatim, weekday retained | P1 |
| PA-M04 | `Date: sometime last week` | verbatim, no error | P1 |
| PA-M05 | YAML front matter with `date` and flow list `attendees: [a, b]` | both extracted | P1 |
| PA-M06 | YAML block-list attendees | extracted | P1 |
| PA-M07 | Malformed YAML (unclosed bracket, bad indent) | no throw; falls back to header lines; warning added | P1 |
| PA-M08 | Labels in mixed case / bold (`**date:**`, `ATTENDEES:`) | recognised | P2 |
| PA-M09 | Both YAML and header lines present | YAML takes precedence | P2 |
| PA-M10 | Attendees with `@`, trailing `.`, extra spaces, empty entries (`a,, b ,`) | trimmed, empty dropped | P1 |
| PA-M11 | No header, no attendees (`untitled.md` style) | `date_text=null`, `attendees=[]`, `attendees_present=false`, items still returned | P1 |
| PA-M12 | `Attendees:` present but empty | `attendees=[]`; decide/document `attendees_present` (true vs false); owners fallback must still work | P2 |
| PA-M13 | Front matter `---` not at file start (after blank line) | not treated as YAML | P2 |
| PA-M14 | Duplicate `Date:` lines | deterministic choice (first), documented | P2 |
| PA-M15 | Attendee names with accents / hyphens (`Zoë Müller`, `Anne-Marie Lee`) | preserved as written | P2 |

## 2. Item recognition

| ID | Input | Expected | Pri |
|---|---|---|---|
| PA-I01 | `- [ ] Priya to send quote by Friday` | owner `Priya`, task `send quote`, due `Friday`, checked=false, form=checkbox | P1 |
| PA-I02 | `- [x]` and `- [X]` | checked=true | P1 |
| PA-I03 | `* [ ]` and `+ [ ]` bullets | items produced | P1 |
| PA-I04 | Nested checkbox at depth 1, 3, 8 (spaces and tabs) | all produced | P1 |
| PA-I05 | `ACTION: Priya to send quote by Friday` | form=action | P1 |
| PA-I06 | `action:` / `Action:` / `- ACTION:` | all recognised | P1 |
| PA-I07 | Table with headers Owner/Action/Due | one item per data row; header and separator excluded; form=table | P1 |
| PA-I08 | Table with columns reordered, mixed-case headers | correct mapping | P1 |
| PA-I09 | Table row with missing Due cell | item produced, `due_text=null`, warning "missing Due column" | P1 |
| PA-I10 | Table lacking Owner/Action/Due header (e.g. Name/Notes) | no items | P1 |
| PA-I11 | Table row with empty owner cell | `owner_text=null` | P2 |
| PA-I12 | Table cells containing escaped pipe `\|` | no crash; cell not split wrongly | P2 |
| PA-I13 | `line` is 1-based and correct, incl. CRLF files and after front matter | match | P1 |
| PA-I14 | Mixed forms in one note | all in source order | P1 |
| PA-I15 | `- [] task` / `- [ ]task` (no space) / `-[ ] task` | defined behaviour, documented; never throws | P2 |
| PA-I16 | `- [y] task` / `- [-] task` | not a recognised checkbox, no item | P2 |
| PA-I17 | Checkbox with empty task text | skipped or empty task with warning; no crash | P2 |
| PA-I18 | Numbered list `1. [ ] task` | defined behaviour documented (not in spec forms: no item) | P2 |

## 3. Owner / task / due splitting

| ID | Input | Expected | Pri |
|---|---|---|---|
| PA-S01 | `Priya N. to send quote` | owner `Priya N.` (initial kept) | P1 |
| PA-S02 | `@anita to book room` | owner `anita` (@ stripped) | P1 |
| PA-S03 | `Karan: freeze invoice edits` | owner `Karan` | P1 |
| PA-S04 | `Update docs — Sam` | owner `Sam` (task — owner form) | P1 |
| PA-S05 | `Sam to X — by Friday` | due `Friday` | P1 |
| PA-S06 | `... due 2026-10-02` / ISO date anywhere | due captured | P1 |
| PA-S07 | `... from 9 Oct` | due `from 9 Oct` | P1 |
| PA-S08 | `Everyone to review prototype`, `Team:`, `Someone`, `TBD` | returned as written, no classification | P1 |
| PA-S09 | No recognisable owner (`Book the venue`) | `owner_text=null`, whole line is task | P1 |
| PA-S10 | Uncertain split (`Review to-do list by hand`) | whole line as task, owner null, not dropped | P1 |
| PA-S11 | Task containing the word "to" and "by" in middle (`Priya to talk to Bob by phone by Friday`) | owner Priya, due `Friday`; task retains `talk to Bob by phone` | P1 |
| PA-S12 | Two dates in one line | deterministic (trailing phrase wins) | P2 |
| PA-S13 | Markup in task (`**bold**`, `` `code` ``, links) | minimal stripping only; text otherwise intact | P2 |
| PA-S14 | Owner is full name `Priya Nair to ...` | full name preserved | P1 |
| PA-S15 | Multiple owners `Priya and Rahul to ...` | whole text handled deterministically (not crash); documented | P2 |
| PA-S16 | Unicode owner `Zoë to ...` | preserved | P2 |
| PA-S17 | Due phrase `by EOD`, `end of next week`, `ASAP` | captured verbatim in `due_text` | P1 |

## 4. Must NOT produce items

| ID | Input | Expected | Pri |
|---|---|---|---|
| PA-N01 | `> - [ ] quoted task` | no item; counted as look-alike | P1 |
| PA-N02 | Nested blockquote `>> - [ ]` and `>- [ ]` | no item | P1 |
| PA-N03 | Checkbox in ``` fence | no item | P1 |
| PA-N04 | Checkbox in `~~~` fence | no item | P1 |
| PA-N05 | Fence with language tag ```` ```md ```` | no item | P1 |
| PA-N06 | Unclosed fence | rest of file treated as in-fence; no throw; warning | P1 |
| PA-N07 | Fence closing with longer fence / different char | handled per CommonMark or documented | P2 |
| PA-N08 | Single-line `<!-- - [ ] x -->` | no item | P1 |
| PA-N09 | Multi-line HTML comment containing checkbox | no item | P1 |
| PA-N10 | Item after a closed comment on the same line (`<!-- c --> - [ ] task`) | defined behaviour, documented | P2 |
| PA-N11 | Unclosed `<!--` | rest ignored; no throw; warning | P1 |
| PA-N12 | Plain bullets, headings, decisions in prose | no item | P1 |
| PA-N13 | Look-alike excluded counts and line numbers recorded | counts match fixtures | P1 |
| PA-N14 | State resets: line after a closed fence/comment is parsed normally | item produced | P1 |
| PA-N15 | `ACTION:` inside fence/quote/comment | no item | P1 |

## 5. Robustness

| ID | Input | Expected | Pri |
|---|---|---|---|
| PA-R01 | CRLF file, LF file, mixed | identical results | P1 |
| PA-R02 | UTF-8 BOM at start | header still recognised (BOM stripped) | P1 |
| PA-R03 | Tabs, trailing spaces | trimmed | P1 |
| PA-R04 | Empty string, whitespace only | returns empty ParsedNote, no throw | P1 |
| PA-R05 | Random bytes / control chars / NUL | no throw | P1 |
| PA-R06 | 1 MB single line; 100k lines | no throw, completes in reasonable time (no regex backtracking blowup) | P1 |
| PA-R07 | 1000-deep nested list | no throw / no stack overflow | P1 |
| PA-R08 | Determinism: same text twice | identical output | P1 |
| PA-R09 | Parser does not touch filesystem or clock | static/mocked check | P2 |
| PA-R10 | Lone `\r` line endings (old Mac) | no crash | P2 |

## 6. Fixture-driven (sample notes)

| ID | Case | Expected | Pri |
|---|---|---|---|
| PA-F01 | 2026-09-30 offsite | items from nested checkbox, `*`, `+`, ACTION and table | P1 |
| PA-F02 | Incident-review (quoted), security-review (fenced), HTML-commented line | zero items | P1 |
| PA-F03 | `untitled.md` | items, null date, no attendees | P1 |
| PA-F04 | Three header date variants | verbatim capture | P1 |
