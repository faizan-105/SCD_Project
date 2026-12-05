# M11: 20 public-evidence-backed student product hypotheses

**Prepared:** 6 December 2026<br>
**Purpose:** desk-research input for M11 and the team's next validation round.<br>
**Status:** evidence-backed problem areas and product hypotheses; not 20 locally validated ideas and not M11 ground-truth labels.

## How to read this

The sources below establish that some student groups face the underlying problem, that a related intervention or product exists, or both. They do not establish demand at Faizan and Abdul's university, willingness to adopt/pay, or that each proposed feature is a defensible business. Several cited studies are from the United States or other single-institution settings; do not transfer their prevalence numbers to Pakistan. Each concept is an AI-generated hypothesis derived from the cited public evidence. The public evidence is recorded separately from the proposed idea and the M11 judgment.

The project team's existing knowledge corpus also contains public education/study tool examples (GitHub records): `TkmKapitan/atlas-student`, `Chiyami1213/study-assistant`, `Safiahafeez/Education_RAG_Assistant`, `Jenish-Shobhit/learntube`, `learningeconomy/LearnCard`, and `jandarbek-CJ/ONLINE-EDUCATION-PLATFORM`. These establish that related implementations exist; repository existence alone is not proof of active users, demand, quality, or commercial competition.

## Candidate ideas

| ID | Product hypothesis | Public evidence signal | Main uncertainty / first test |
|---|---|---|---|
| RW-01 | Course assignment deadline reminders with student-entered tasks | A study of 564 app users examined educational nudges around assignment deadlines; many users adjusted reminder timing. [E1, E2, E3] | Interview students at the team's university about missed deadlines and how they currently track them. |
| RW-02 | Syllabus-to-calendar assignment extraction with user confirmation | Deadline reminders have been studied as an intervention, while EDUCAUSE surveys students' technology and course experience. [E1, E2, E3] | Test extraction accuracy on real syllabi; never silently create or change due dates. |
| RW-03 | Weekly workload view that groups deadlines across courses | Assignment timing and student stress/performance have been examined in a quasi-experiment. [E1, E2, E3] | Determine if cross-course workload visibility is a recurring pain, and compare with calendars/LMS features. |
| RW-04 | Break large assignments into editable milestone checklists | Deadline-nudge research supports testing timely prompts; it does not establish that automated milestone generation works. [E1, E2, E3] | Run a manual one-week prototype; measure completion and whether suggestions are useful. |
| RW-05 | Course-based study-group scheduler matching classmates' free time | Research reports positive effects in some structured peer-learning settings, but results depend on context; another study found no exam-score gain from informal groups. [E4, E5, E6] | Verify local scheduling friction with one course before coding; a schedule matcher is not itself proven to improve grades. |
| RW-06 | Peer tutor directory filtered by course and availability | A randomized peer-tutoring study found gains in study behavior and course outcomes in its context; a meta-analysis reviewed 27 studies. [E7, E8, E4] | Ask departments and students whether tutors already exist and what trust/payment constraints apply. |
| RW-07 | Small-group tutoring session booking and attendance reminders | Peer tutoring has experimental and synthesis evidence; the effect of a booking app itself is untested. [E7, E8, E5] | Pilot with one tutor/cohort and compare attendance to the existing scheduling method. |
| RW-08 | Inclusive study-group formation that lets students request matching support | A large-course study examined inclusive group formation; separate peer-learning studies give context on structured group support and tutoring. [E9, E6, E7] | Co-design privacy, consent, and matching criteria with students; don't infer identity traits. |
| RW-09 | Course-material price comparison and lower-cost alternatives list | Student and faculty surveys found affordability affected required-material choices and some students went without materials. [E10, E11, E12] | Localize to the team's actual books, currency, vendors, and lawful links; validate prices with students. |
| RW-10 | Student-to-student used textbook exchange for a department | Student and faculty surveys report material-cost trade-offs and student affordability behaviors. [E10, E11, E12] | Verify current informal groups and safety/payment practices; test listings with one course. |
| RW-11 | Open educational resource (OER) finder for a named course | The affordability survey found OER use increasing in its sampled college; it does not prove a useful OER exists for every course. [E10, E11, E12] | Ask faculty to verify alignment, license, edition, and learning outcomes for local course materials. |
| RW-12 | Library-reserve and legally accessible reading guide | Course-material affordability evidence suggests access is a real issue; library reserve availability is an institutional-data integration question. [E10, E11, E12] | Check the university library's existing systems and permissions before proposing integration. |
| RW-13 | Student aid/benefit eligibility explainer with links to official services | U.S. GAO found substantial non-receipt among potentially eligible food-insecure college students; this is U.S.-specific. [E14, E15, E17] | Do not port U.S. benefit rules. Identify equivalent local programs and have a qualified local office verify content. |
| RW-14 | Campus food-resource map with opening hours and eligibility information | Multi-institution surveys report food/basic-needs insecurity in U.S. samples. [E15, E16, E14] | The team's university may have no dorm or pantry; first map actual local services and ask students before proceeding. |
| RW-15 | Financial-aid application checklist and deadline tracker | Student financial-wellness surveys include reported financial difficulty and application-process stress in U.S. samples. [E17, E16, E14] | Find a local aid office and test whether students actually miss steps; avoid collecting sensitive financial records. |
| RW-16 | Student support-service directory with simple eligibility/referral steps | Official reports describe overlapping basic-needs barriers and institutional recommendations. [E15, E16, E17] | Validate every local service, eligibility rule, language, and contact before launch; stale guidance could harm users. |
| RW-17 | Per-course AI-use policy summary built from instructor-approved syllabus text | University surveys show students encounter varying AI policies and some report uncertainty. [E18, E19, E20] | Test against actual syllabi and require exact citations; instructor policy remains authoritative. |
| RW-18 | AI-use acknowledgement/citation helper for assignments | Student surveys and research report concerns about policy, integrity, and how to cite or disclose AI use. [E18, E19, E21] | Avoid claiming a citation makes use permitted; test with faculty and policies across departments. |
| RW-19 | Searchable course FAQ that answers from cited syllabus/official course documents | Public student-tech and AI-policy research supports investigating information access and policy variation, not the accuracy of an AI assistant. [E2, E18, E20] | Prototype retrieval-only answers; evaluate wrong-answer rate and abstention on real course documents. |
| RW-20 | Accessibility/accommodation process guide linked to official university services | U.S. GAO examined challenges students with disabilities face accessing higher education accommodations; EDUCAUSE asks students about barriers to registering with disability services. [E2, E22, E23] | Work with local disability-services staff/students; do not give medical advice or replace official accommodations decisions. |

## Source register

- **E1 — Automated Educative Nudges to Reduce Missed Assignments in College.** Peer-reviewed study; reports 564 app users, with 55% changing reminder timing for at least one course. [IEEE article](https://doi.org/10.1109/TLT.2021.3064613).
- **E2 — EDUCAUSE 2024 Students and Technology Survey.** Survey instrument covers student technology experiences, campus internet access, accessibility-service registration barriers, and course AI policies. [EDUCAUSE](https://www.educause.edu/research-and-publications/research/analytics-services/surveys/2024/educause-student-survey).
- **E3 — The Impact of Homework Deadline Times on College Student Performance and Stress.** Quasi-experiment in business statistics; narrow study and not proof that any planner improves outcomes. [Taylor & Francis](https://www.tandfonline.com/doi/full/10.1080/26939169.2024.2441692).
- **E4 — Do Cooperative-Based Learning Groups Help Students Learn Microeconomics?** 1,389 students across 10 courses at one Taiwanese public university; context-specific result and caveats. [SAGE](https://journals.sagepub.com/doi/10.1177/2158244020938699).
- **E5 — Inclusive Study Group Formation at Scale.** Study in a 1,000+ student introductory engineering/CS course. [Paper](https://arxiv.org/abs/2202.07439).
- **E6 — Studying with Friends in Introductory Biology.** Study groups were popular, but this setting found no significant exam-score effect. [PubMed Central](https://pmc.ncbi.nlm.nih.gov/articles/PMC13470845/).
- **E7 — Tutoring in (Online) Higher Education: Experimental Evidence.** Randomized peer-tutoring study in German university economics courses; context-specific. [CESifo working paper](https://www.ifo.de/DocDL/cesifo1_wp9555.pdf).
- **E8 — The Impact of Peer Tutoring Programs on Students' Academic Performance in Higher Education: A Meta-Analysis.** Synthesis of 27 experimental and quasi-experimental studies. [ERIC record](https://eric.ed.gov/?id=EJ1488452).
- **E9 — Inclusive Study Group Formation At Scale.** ACM SIGCSE paper/pilot evidence. [Paper record](https://arxiv.org/abs/2202.07439).
- **E10 — Assessing textbook affordability before and after the COVID-19 pandemic.** Student/faculty surveys at a single private liberal-arts college. [Journal of Academic Librarianship](https://doi.org/10.1016/j.acalib.2024.102864).
- **E11 — 2023 National Survey on Student Course Material Affordability.** Public survey report. [Report](https://www.opentextbookproject.org/reports/bva/2023_student_course_material_affordability.pdf).
- **E12 — Illinois Course Materials Survey student perspective.** NIU summarizes a statewide survey with 4,617 responses from 52 Illinois institutions. [Northern Illinois University](https://www.niu.edu/open-education/affordable-course-materials/student-perspective-survey/index.shtml).
- **E13 — Project corpus examples.** Public implementations include [atlas-student](https://github.com/TkmKapitan/atlas-student), [study-assistant](https://github.com/Chiyami1213/study-assistant), [Education RAG Assistant](https://github.com/Safiahafeez/Education_RAG_Assistant), [LearnCard](https://github.com/learningeconomy/LearnCard), and [ONLINE-EDUCATION-PLATFORM](https://github.com/jandarbek-CJ/ONLINE-EDUCATION-PLATFORM). These demonstrate existing implementations, not adoption.
- **E14 — Supplemental Nutrition Assistance Program: Estimated Eligibility and Receipt among Food Insecure College Students.** U.S. GAO estimates; U.S. policy context only. [GAO](https://www.gao.gov/products/gao-24-107074).
- **E15 — 2023–2024 Student Basic Needs Survey Report.** 74,350 responses across 91 institutions in 16 U.S. states; sampled population caveats apply. [The Hope Center](https://hope.temple.edu/research/hope-center-basic-needs-survey/2023-2024-student-basic-needs-survey-report).
- **E16 — Minnesota 2024 Student Basic Needs Annual Report.** State-specific report and recommendations. [Minnesota Office of Higher Education](https://ohe.mn.gov/reports/student-basic-needs-annual-report).
- **E17 — Student Financial Wellness Survey Fall 2024 results.** U.S. institution sample; use for idea generation, not local prevalence. [Trellis/ERIC report](https://files.eric.ed.gov/fulltext/ED673751.pdf).
- **E18 — UBC student survey: Navigating AI in the Classroom.** Reports student concerns around inconsistent course policies in this institutional setting. [University of British Columbia](https://woh.arts.ubc.ca/navigating-ai-in-the-classroom-a-student-survey/).
- **E19 — UC Davis Generative AI Student Survey.** Undergraduate survey program and results. [UC Davis](https://cee.ucdavis.edu/GenAISurvey).
- **E20 — Student perceptions of generative AI in university courses.** Survey of 982 students and 76 faculty at one U.S. public university. [Springer](https://link.springer.com/article/10.1007/s10755-024-09774-w).
- **E21 — Analysis of Generative AI Policies in Computing Course Syllabi.** Analysis of computing-course syllabi. [Paper](https://arxiv.org/abs/2410.22281).
- **E22 — Higher Education: Education Could Improve Information on Accommodations for Students with Disabilities.** U.S. GAO review and discussion groups. [GAO](https://www.gao.gov/products/gao-24-105614).
- **E23 — National Report on Disabled College Student Experiences.** Research/report resource. [National Disability Center for Student Success](https://nationaldisabilitycenter.org/resources/national-report/).

## What this completes for M11

- A documented, source-linked set of 20 candidate problem/solution hypotheses for team review.
- A source register that distinguishes studies, government reports, university surveys, and existing software examples.
- A preliminary risk/transferability note for each concept, including the fact that several prevalence sources are U.S.-specific.

## What still blocks a valid M11 accuracy result

The M11 evaluation code expects a `human_verdict` for every case. These public sources do not reveal the correct GO/PIVOT/NO-GO decision for the team's project and cannot replace local user interviews, the team's feasibility estimates, or reviewer agreement. Therefore these 20 candidates are **not** inserted into `cases.jsonl`, and no AI-proposed verdict is reported as M11 accuracy. To finish a defensible evaluation, select 20 of these (or use your own), gather local evidence, fill all six dimensions with traceable evidence, and have Faizan and Abdul independently agree on the labels. Then run the existing before/after evaluator on the same reviewed inputs.

For the current selected concept (RW-05 / GO-05), the separate [real-world assessment](GO-05_REAL_WORLD_ASSESSMENT.md) recommends a one-course pilot, but states clearly that local student interviews are still needed.
