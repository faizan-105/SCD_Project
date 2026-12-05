# GO-05 real-world desk assessment

**Idea:** A course-based study-group scheduler that matches classmates by free time.<br>
**Prepared:** 6 December 2026<br>
**Evidence type:** Public-source desk research. No students at the team's university were interviewed for this assessment.<br>
**Status:** Preliminary; not a validated local demand finding and not a team-approved M11 gold label.

## Findings

### Demand and learning value

There is credible research that students form course study groups and can benefit from them. A study of 1,389 students across ten intermediate-microeconomics courses at one Taiwanese public university found that about 60% participated in cooperative learning groups and reported a positive relationship with course performance using an instrumental-variable analysis. The authors also discuss limits around endogeneity and the single subject/institution context. This supports the value of peer study, but does **not** establish that students have recurring difficulty finding a shared time.

A separate undergraduate STEM study reports over 2% average assessment-score benefit for participants in an instructor-supported study-buddy program. An ACM study of inclusive study-group formation in a 1,000+ student introductory engineering/CS course found that underrepresented students requested matching support more often. These findings support group formation and matching as useful functions, though neither directly tests this team's schedule-matching product or local university.

### Competition and differentiation

Direct competition is already visible. MysMatch says it matches university students by program, level, and courses and lets them find study partners and chat. Studa advertises matching by subject and learning style, study groups, and planning study sessions. Generic substitutes include Doodle group polls for finding a shared time and Google Calendar booking pages. Therefore “find classmates and schedule study” alone is not a clear differentiator.

A narrower hypothesis may remain: **within one course, suggest groups only when classmates share both course enrollment and actual free time, without requiring calendar access**. The sources reviewed do not demonstrate that current products fail at this specific workflow, so this is an opportunity to test, not an established gap.

### Feasibility and risk

A small prototype appears feasible within the earlier 40-hour estimate and 80-hour team availability if it uses manually entered availability, course codes, and simple overlap matching. Calendar integrations, messaging, identity verification, and campus-wide adoption would expand scope and should stay out of the first MVP.

Availability can reveal personal routines. Minimize risk by collecting only user-entered weekly time blocks, making them private to matching, allowing deletion, avoiding location and calendar-import permissions, and providing block/report controls for contacts.

## Preliminary recommendation

**AI desk-research recommendation: PIVOT to a one-course pilot; do not treat the broad GO proposal as proven.** Research supports peer study and existing products demonstrate demand for matching, but public desk research does not establish a local unmet scheduling problem or a defensible differentiator. This recommendation is an inference from the sources above, not a measured local verdict.

The real-world question to test is: *Do students in one target course repeatedly fail to find a shared study time, and would they use a course-only matcher with manual availability?*

## Fast local validation before building

Ask 10 classmates from one course the same neutral questions. Do not pitch first:

1. In the last month, did you try to arrange a study session with classmates?
2. How did you find the group and choose a time?
3. Did scheduling fail or take repeated messages? Give one recent example.
4. Which tools did you use (course chat, WhatsApp, Discord, Doodle, Calendar, other)?
5. Would you enter weekly free-time blocks into a course-only matching tool? What would stop you?
6. Would you join a one-week manual pilot for this course? If yes, provide contact details only on a separate voluntary sign-up sheet.

Use a simple pre-set decision rule for this small pilot: proceed to a prototype only if at least 6 of 10 report a recent scheduling problem and at least 5 volunteer for the pilot. This is a quick product-screening heuristic, not statistical proof. Record counts and anonymized notes; do not record names with answers.

## Relationship to the M11 case files

The approved 20-case AI set remains a **synthetic logic-coverage fixture** with fictional evidence IDs. GO-05 in that set was changed to the course-based study-group scheduler at the team's request, and its proposed class remains GO for that synthetic fixture. This public-source desk assessment is separate and reaches a more cautious recommendation. Do not copy the research citations into the synthetic case's fictional evidence IDs or report its recommendation as an actual user-reviewed M11 label.

## Sources

- Chen & Lin, *Do Cooperative-Based Learning Groups Help Students Learn Microeconomics?*, 2020, 1,389 students across 10 courses: [SAGE journal article](https://journals.sagepub.com/doi/10.1177/2158244020938699).
- Undergraduate reciprocal study-buddy research: [Journal of Microbiology & Biology Education](https://journals.asm.org/eprint/UMTBEDXEBKJKPBQB7PEZ/full).
- *Inclusive Study Group Formation at Scale*, tested in a 1,000+ student introductory engineering/CS course: [ACM SIGCSE paper record](https://arxiv.org/abs/2202.07439).
- [MysMatch product description and FAQ](https://www.mysmatch.com/).
- [Studa listing on Google Play](https://play.google.com/store/apps/details?id=de.studa).
- [Doodle group-poll guide](https://help.doodle.com/en/articles/9823082-introduction-to-group-poll).
- [Google Calendar appointment schedules](https://support.google.com/calendar/answer/11608416?co=GENIE.Platform%3DDesktop&hl=en).
