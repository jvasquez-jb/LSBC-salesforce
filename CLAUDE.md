# LSBC Salesforce build

Louisiana State Board of Cosmetology, Phase 1 on Public Sector Solutions. The design is
[docs/LSBC_Solution_Design.md](docs/LSBC_Solution_Design.md). Read the section for the phase
you are working on before building, and section 9 for what the org actually provisions.

## Working rules

- At the end of each phase, update the admin guide, a Claude Doc titled "LSBC Salesforce Admin
  Guide" (<https://claude.ai/artifact/3zfR5LEknYU6f9EebqB3xy>). It is written for a new admin: what
  each object, field, rule and flow does, with a Mermaid diagram for each flow and branching rule,
  and encrypted fields marked. No requirement IDs.
- At the end of each phase, also add scripts to the UAT doc, "LSBC UAT Scripts"
  (<https://claude.ai/artifact/Pv2nDG8sGtdwZsnnQTQgAG>). The build team and the Board run the same
  scripts, so don't split them by tester. Each script has an ID, steps on named test records, the
  expected result and a Result dropdown. Fails go in its Defect log. When the portal or staff tools
  start calling a rule, add scripts that test it through the real screen.
- At the end of each phase, update "LSBC Client Questions"
  (<https://claude.ai/artifact/YatXF6tvuQRESxJ8VaDawj>): every question waiting on LSBC, the Board,
  OTS or Salesforce, with who to ask, when it's needed and a Status dropdown. Add new questions as
  they come up; close answered ones once the build and design reflect them.
- Portal forms match LSBC's paper PDFs in `docs/` section by section. "LSBC Application Form Field
  Mapping" (<https://claude.ai/artifact/6sUaehTcvisoaMyeu822Rf>) maps every PDF field to its
  Salesforce field, for the Board. Update it whenever a form's field or mapping changes; the Board
  approves new form fields from it. Signatures are a certification checkbox, typed name and
  timestamp, never DocuSign or another e-signature product.
- Whenever an object, field or relationship changes, update "LSBC Data Model"
  (<https://claude.ai/artifact/9Jz5Cz3thQrdYjRwFDTCfj>): one Mermaid ER diagram per area, showing
  custom and key standard fields, encrypted fields marked, no requirement IDs. Mark planned fields
  as planned until they deploy.
- With every deployable change (each commit that touches `force-app`, `data/` or `scripts/`), update
  "LSBC Deployment Manifest" (<https://claude.ai/artifact/XfhVuAzpXfoDxYPsR2SU5X>), which Jonathan
  deploys from with Gearset: its metadata-by-phase table, data to load, post-deployment steps and a
  dated change log row. Regenerate `manifest/package.xml`
  (`sf project generate manifest --source-dir force-app --name manifest/package.xml --output-dir .`)
  in the same commit. Any sandbox-specific value added to metadata (a user, an email address, a
  status) goes in its "before deploying to production" list.

- Deploy straight to the `LSBC-Partial` sandbox (default org). No scratch orgs.
- Requirement IDs (`DM-01`, `BR-04`, …) go in commit messages and Jira only. Never put them in
  metadata descriptions, help text, labels or anything an admin sees in Setup: a future admin
  won't know what they mean. Write descriptions in plain language.
- Naming follows the [CFPB Salesforce Naming Conventions](https://github.com/cfpb/salesforce-docs/blob/master/_pages/Salesforce-Naming-Conventions.md)
  and, for flows, [Automation Champion's flow conventions](https://automationchampion.com/2021/11/09/naming-conventions-for-salesforce-flow/).
  **List every proposed label and API name to Jonathan before creating it.**
  - Objects, fields, record types, permission sets: whole words, PascalCase, no spaces or
    underscores. `ForYear__c`, record type `NewLicensure`, permission set `SchoolAdministrator`.
  - Flow label per Automation Champion; API name is the label minus spaces and punctuation.
    `Record-Trigger: Business License After Save` → `RecordTriggerBusinessLicenseAfterSave`;
    `Screen Flow: Account Add Stop Code`, `Subflow: Stop Code Sync`,
    `Business License Schedule: Expired And Lapsed Licenses`.
    One record-triggered flow per object per context; later phases add to it.
    Exception: portal screen flows show their label to applicants (the Save for later dialog, saved
    and error messages), so their label is plain ("License Renewal", "Sign Up") and the convention
    label opens their description; the API name still follows the convention. The map is
    `PORTAL_LABELS` in `flowkit.py`.
  - Flow elements use the article's prefixes, the one sanctioned underscore: `varB_`, `varT_`,
    `varR_`, `forD_`, `textT_`, `choice_`, screen-initial components (`ASC_Category`). Elements read
    `Get <Object>`, `Set <Field> to value`, `Loop Through <Objects>`; decisions are questions.
  - BRE decision matrices and expression sets: area + purpose, `FeeLateCalculation` (label
    Fee Late Calculation).
  - Validation rules: `<Field><Rule><Dependency>` in PascalCase, e.g. `TotalHoursMax192MonthlyHours`;
    plain-language error message.
  - Standard objects and fields keep Salesforce's spelling.
- Every custom field goes on its object's page layout (read-only when a flow or the applicant sets it)
  and gets field access in `PublicSectorAccessAdminPSL`, in the same change that creates it. If the
  object's layout isn't in `force-app`, retrieve it first. Run `python3 -I scripts/checks/field_coverage.py`
  before committing; it must pass. The only field kept off layouts is the social security number
  (`EXCEPTIONS` in the script).
- A picklist whose values are used on more than one object is a global value set, referenced by
  each field. Never copy the same values inline on two fields. Example: `Parish`, used by
  `Account.Parish__c` and `Contact.HomeParish__c`.
- Person-level fields go on Contact (they surface on the Person Account as `__pc`). Account custom
  fields are for business accounts.
- Standard objects first (`PR-01`). Declarative first: Flow + Business Rules Engine; LWCs only for
  the cases listed in `PT-18`. Business logic never lives in a component (`PR-05`).
- Shield is in scope. Avoid formula, filter and list-view dependencies on fields on the
  encrypted list (`SEC-04`).
- The portal is built now but not published until March or April 2027.
- When a decision changes the design, update the doc and add a row to its section 10 change log.

## Build phases

| Phase | Scope | Status |
|---|---|---|
| 0 | Foundation: Person Accounts, record types, repo, doc corrections | Done |
| 1 | Data model (section 1), encrypted field list | Done |
| 2 | Security (5.1), `OPEN-11` ACR sharing spike | In progress. Staff security built 19 Nov 2026 from the agreed access matrix; `OPEN-11` access and the 14 school forms built 19 Nov 2026; three Board answers on the school forms wait for Phase 7 |
| 3 | Business rules (section 2) | Done. Eligibility rules built, called from Phase 5 and 6 |
| 4 | Cases and violations (section 4) | Done |
| 5 | Portal (section 3) | Done. School Administrator and Business Owner forms wait for Phase 2 |
| 6 | Staff tools, reports, cutover (PT-15–17, DM-18c, section 5) | Done. Staff app LSBC Licensing; access waits for Phase 2 |
| 7 | Licences and staff users: Public Sector Access and Document Checklist seats for every staff user and the Default Workflow User, Industry Service Excellence seats for desks that read stop codes, Industries Visit seats for Front Desk, Front Desk Supervisor, Program Manager and Inspector users, real desk users; portal seats come with the 11,000 monthly logins from 15 Jan 2027 (check production counts then). The open Client Questions, taken to the Board at Jonathan's December 2026 meeting | December 2026 to January 2027 (Jonathan, 19 Nov 2026). Doesn't block Phase 2 |

### Phase 2 status

Built 19 Nov 2026 (commit `d9c3eb7`) from `docs/LSBC Access Matrix.xlsx` by `scripts/generators/security.py`:
18 permission sets, a permission set group per desk with a `<Desk>Muting` set capping it at the desk's Sharing
Settings column, 142 sharing rules, org-wide defaults (Account, Case, Opportunity Private; License Type, Training
Course, Course Offering Public Read Only), profile `LSBC Standard User`, public groups (members:
`scripts/apex/SecurityGroupMembers.apex`), queue members, report folder sharing. The staff action flows run in
system context with sharing and only for the desks whose blocks grant them. Field history (carry-over 3, 7, 11)
and the staff Home page (19) were built by the demo-feedback session. Also built (`f7749da`): the refund verifier must differ from the requester (`Payment__c.RefundRequestedByUser__c`, rule `RefundVerifiedByNotRequestedBy`); confidential complainants show only to holders of `ViewConfidentialComplainant` (permission set `ConfidentialComplainantAccess`: Executive Director, Compliance Officer, Program Manager, admins), through field sections on the Public Complaint page (`SECTION_RULES` in `pagegen.py`). Administrators get every gated staff flow through `PublicSectorAccessAdminPSL`. A Public Sector-licensed set can't hold custom permissions either, and it silently drops Payment, Payment
Allocation, Certification Number Counter, Fee Product, Record Alert and Document Checklist Item (deploy succeeds,
permissions missing): the generator puts those in an unlicensed `<Block>Extra` set in the same groups (`NON_PSL`).
A set's licence can't be removed once created. Tim Owens' user is deactivated (2 Dec 2026): its Salesforce licence went to the LSBC Automation user. `desk_access.py` now runs
with William Bunch, with Jonathan's agreement each time: switch him to LSBC Standard User, remove his `PublicSectorAccessAdminPSL`,
give him Document Checklist, Industry Service Excellence and Industries Visit licences, and undo all of it afterwards. Check access with `UserRecordAccess` and the
group's `ObjectPermissions` (via `PermissionSetAssignment.PermissionSetId`). A checklist item takes its access
from its parent application, so the accommodation documentation item is hidden in the screens instead: its page's
details and Files show only with `ViewAccommodationDocuments`, and validation rule `StatusEditOnlyWithAccommodationAccess` stops
others changing its Status except to Pending (an upload) or as a portal user (`AccommodationAccessExtra`: Reciprocity, Testing,
Program Manager, admins; `HIDE_RULES` in `pagegen.py`). Every desk group includes `force__DocumentChecklist`, and
every staff user needs the Document Checklist licence (`DocumentChecklistPsl`) or no checklist item page opens.
Tim has both. `EstablishmentNumberCounter__c` sits with `CertificationNumberCounter__c` in ApplicationProcessingExtra.
Staff Home by desk and inspection visit access (4 Dec 2026, commits `28221f7`, `1d12a1c`, `c6735f7`): see the Staff Home and
Inspection Visits org notes. `desk_access.py` passed for all 13 desks with William Bunch as the test user (moved through the desks,
then put back on System Administrator, role Executive Director, `PublicSectorAccessAdminPSL`); UAT SEC-15 to SEC-19 passed on screen.

Decided 19 Nov 2026 (Jonathan): licences move to Phase 7 (January 2027) and don't block Phase 2. William is LSBC's
long-term admin (Business Rules Engine Designer seat, Letter Templates). Only admins publish Board documents on the
portal. No one edits a note or activity they didn't write (Erin's audit concern): notes already open view-only to
everyone but their author, because the org's file setting "Set by record" is off (`enableFileShareSetByRecord`
false: keep it off); tasks and events get a rule.

`OPEN-11` spike (19 Nov 2026): a sharing set mapping on `Contact.RelatedAccount` works without code (portal
licence Customer Community Plus Login) but can't filter by Account Contact Relation role (`roles` is refused): a
Booth Renter saw the salon and its licence, and instructors would see a school's students. A manual share
(`AccountShare`, `BusinessLicenseShare`, …) to the portal user works, and a flow can create share records. So
Owner, Manager and School Administrator access is share records (Read on the business, its licences, business
applications, violations and fees) kept by `SubflowPortalBusinessAccessSync` (`scripts/generators/portalaccess.py`,
which also patches the triggers): the relation, user, licence, business application, violation and fee triggers
tick `Account.PortalAccessSyncPending__c`, and `RecordTriggerAccountAfterSave` runs it in the background, as the
stop code sync. It removes only portal logins' manual shares, never staff ones, and never shares a record to its
owner. Students' records are never shared to a school: school screens read them filtered by the relation.
Accounts can't be owned by a queue, so Decide passes a portal-created business to the approving staff member.
Activities: `SubjectDescriptionEditOnlyByCreator` on Task and Event and `RecordTriggerTaskBeforeDelete` /
`RecordTriggerEventBeforeDelete` (admins included; admin test-data clean-up deletes only its own tasks).

Still open:

1. School forms built 19 Nov 2026 (all 14 remaining forms, My School, My Businesses). The Board's answers on the
   school certifying for the student, how long a student registration lasts, and whether a Notice of Termination still
   needs the paper student license wait for Phase 7 (Jonathan's December meeting), with the other open Client Questions. My School and My Businesses are in the portal's profile
   menu (top right), not the main menu, since most portal users are neither.

## Org notes

- Business Account record types deployed: `Establishment` (default), `School`, `Organization` (`DM-01a`).
- Person Accounts are enabled. The record type is labelled `Person`; its developer name stays `PersonAccount`.
- Staff access (Phase 2): edit `docs/LSBC Access Matrix.xlsx`, run `python3 -I scripts/generators/security.py`, deploy
  permission sets, muting sets, then groups, then sharing rules. A permission set carrying the Public Sector Access
  licence can't grant apps, Apex or Visualforce: those sit on the `LSBC Standard User` profile. Read on an object
  sometimes needs read on another (applications need License Type, Account needs Contact, Visit needs Location,
  RegulatoryCode needs RegulatoryAuthority): `DEPENDS` in the generator. A muting entry that mutes Edit must also
  mute Delete and Modify All; muting Read mutes everything. Account can be Private only with Opportunity Private in
  the same deployment. "All records" criteria rules use `Name` (Case: `CaseNumber`) not equal to blank; `CreatedDate`
  is refused. Read goes to AllStaff only when every desk reads the object; otherwise to each desk that reads it
  (and to "Edit (some)" desks for the rest): a case shared to AllStaff gave every desk read on its account through
  implicit parent sharing, even desks with no case permission. Removing a rule needs a destructive-changes manifest
  (`--manifest` + `--post-destructive-changes`); deploying the sharing rules file doesn't delete it.
  `python3 scripts/checks/desk_access.py <test user id> [Desk,...]` moves a test user through the desks and compares
  record access, staff flows and custom permissions with the matrix; all 13 desks passed on 19 Nov 2026. Rerun the generator after any flow generator: it sets the staff action flows' run mode and run
  restriction. Refresh `security_fields.json` when fields are added (query in the generator's docstring).
- Admin access comes from the permission set group `force__Public_Sector_Solutions_Admin`.
  Field access for PSS objects is granted by `PublicSectorAccessAdminPSL` in that group (added to the
  group in Phase 1; after changing it, wait for the group status to return to Updated). Add new
  admin field access there. Don't create separate admin permission sets.
- Training Course's API name is `TrnCourse`, not `TrainingCourse`.
- Holds attach to the holder (Person or business Account), not the licence. Accepted; the Board may
  revisit.
- Encrypted field list: build the fields now, encrypt when Shield arrives. No Board approval needed.
- Date of birth is `Contact.DateOfBirth__c` (`DateOfBirth__pc`), never the standard `Birthdate`/`PersonBirthdate`:
  Shield can't encrypt the standard field, so it stays empty. Never filter, sort or search on the date of birth;
  read it after finding the person another way.
- Reference data (fee codes, stop-code files, violations list, programme hours) not yet received.
  Use placeholders and flag them; don't invent values.
- BRE in this org:
  - Test an expression set through `POST /services/data/v66.0/actions/custom/runExpressionSet/<Name>`
    with `{"inputs":[{...}]}` (the same action Flow uses). The Connect `business-rules` endpoint rejects the name.
  - A rule change is a new version, never an edit to the active one (Salesforce: production rejects
    in-place edits). Put it in its own file,
    `force-app/main/default/expressionSetVersion/<Name>_V<n>.expressionSetVersion-meta.xml` (metadata
    type `ExpressionSetDefinitionVersion`; retrieve the current version with
    `sf project retrieve start --metadata ExpressionSetDefinitionVersion:<Name>_V<n-1>` to start from),
    with the next `rank` and `versionNumber`, `startDate` today and `status` Active, and deploy only
    that file. The old version stays active, so nothing goes offline. Which overlapping active version
    runs was not proven (the test V2 was identical): on the first real change, test through
    `runExpressionSet` that the new logic answers, then deactivate the old version.
    Never redeploy the whole `expressionSetDefinition` file once a version in it is active: that is
    what fails with "LatestVersionSnapshotId not found". Tested 19 Nov 2026 on `EligibilityInstructorCE`.
    Version descriptions max 255 characters. Decision matrices take new versions too (`FeeSchedule` V3).
  - Rule calls are metered: each staff seat brings 6,000 a year. LSBC's order (7 Oct 2026) prepays 30,000
    (15 Oct 2026 to 14 Oct 2027; the sandbox's `RulesEngineCallsLimit` of 2,500 a month is this block) and
    120,000 more from 15 Jan 2027. Going over is billed, not stopped. Rules stay in the rules engine (Jonathan,
    30 Nov 2026); LSBC sizes extra calls at renewal from real use. Don't add rule calls per record in schedules
    or triggers without counting them.
  - Every expression set variable must be an input, an output or a constant. A working variable
    that is neither breaks the Flow action ("type mapping … is not a supported type"), though the
    REST test passes. Fold working values into the output formulas.
  - No `ADDDAYS`; add days with `Date + Number`. `DATE`, `YEAR`, `MIN`, `IF` work.
  - `ISBLANK` never matches a blank Text input. Compare against the expected values instead
    (`Result != "Pass" && Result != "Fail"`). `ISBLANK` works on Date and Number. `ADDMONTHS` works.
  - A Date output comes back as midnight GMT, which Flow reads as the previous day in Pacific. Map it
    to a DateTime variable (`outputParameters`, not stored automatically) and add 17/24 for noon
    Louisiana time, as `ScreenFlowIndividualApplicationDecide` does.
- Decision matrix rows are data, not metadata. Deploy the definition as Draft, load rows with
  `POST /services/data/v66.0/connect/omnistudio/decision-matrices/<matrixId>/versions/<versionId>/rows`
  and body `{"rows":[{"rowData":{...}}]}` (a direct `CalculationMatrixRow` insert skips the hash key),
  then redeploy as Active. Row sources live in `data/decisionMatrices/*.csv`. Test with
  `POST /services/data/v66.0/actions/custom/runDecisionMatrix/<Name>`. An unmatched input returns blank outputs.
- Flow: an empty Text variable is null, and `CONTAINS(null, …)` is null, not false, so it fails an
  "equals false" check. Prefix the haystack: `CONTAINS(";" & {!varT_List}, …)`.
- A screen text input or multi-select left empty after a visit is an empty string, not null: test it
  with Is Blank (or a trimmed formula), never Is Null. Radio buttons reject Is Blank; Is Null works there.
- State and Country picklists are on. Screen addresses use the standard Address component
  (`flowruntime:address`, `required` input for the asterisks), which shows Country and State dropdowns but
  takes *names* as defaults (`Louisiana`, `United States`), matched against the list in the page's language: the Spanish
  list says "Estados Unidos" (states and the Vietnamese list stay English), so the country default is the flow formula
  `forT_AddressDefaultCountry` (`IF($Label.PortalLanguageCode = "es", …)`), and a country on file is shown through it when
  it is the US (`SubflowApplicantDetails`, 2 Dec 2026). Its `country`/`province` outputs are names in the page's
  language ("Estados Unidos" in Spanish, which the name field refuses), so save `countryCode`/`provinceCode` (`US`,
  `LA`) to the `…Code` fields (`PersonMailingCountryCode`, `ShippingStateCode`) and compare `countryCode` in formulas
  (1 Dec 2026). Never write a name into a `…Code` field (restricted picklist error). Saving a state without a country fails.
  In the browser driver, open its dropdowns with focus + ArrowDown; a click doesn't open State.
- A radio button with a fixed default resets when its screen is reached again through a connector,
  even with "remember values". An error screen that sends the user back uses the real Back button
  (`allowBack` true, `allowFinish` false, `backButtonLabel`).
- Stop code syncs from record triggers run in the background: each trigger ticks
  `Account.StopCodeSyncPending__c` on the holder and `Record-Trigger: Account After Save` (Run
  Asynchronously) unticks it and runs `Subflow: Stop Code Sync`, once per holder per save. New triggers
  that affect holds tick the flag; never call the sync subflow from a record trigger (three syncs in one
  portal save hit the 100-query limit). Schedules still call it directly. Holds appear seconds after a save. Deletes that affect holds tick the flag in a before-delete trigger (`RecordTriggerAccountContactRelationBeforeDelete`); the background sync runs after the record is gone.
- Stop code rules tightened (15 Dec 2026, Jonathan, before the full CLOSE load): `SubflowStopCodeSync` skips a dormant person (has licences, all lapsed
  more than 36 months, no application in that time, no returned payment, no overdue fee): nothing opens or ends until they apply. Code 15
  counts only operator and instructor licences (`GetRestorationTypes`; permits need no restoration exam; blank Period Ends skipped); codes 6, 7
  and 9 need a current booth permit or instructor licence; a school with no current School licence gets no code 3 (`SetClosedSchoolCodes`
  ends an open one). The Board should confirm the restoration types. `scripts/migration/check_derived_holds.py` recounts a load's holds
  offline: full scope 11,405 people with an automatic hold (68,035 before), 1,161 of them current licensees, 51,907 dormant skipped.
- Flow runs interviews for a batch of records together, element by element, so several records for
  the same Account in one save or one scheduled run all read before any writes. Anything that
  creates records per holder needs a gate: the stop code triggers and schedules get the holder's
  first record (same save: same `LastModifiedDate`; schedules: same window), sorted by Id, and only
  that record's run syncs. Flow can't filter `Id` with "less than". The sync subflow also ends
  duplicate open holds, keeping the oldest.
- The org time zone is America/Chicago (Central), Louisiana's own (agreed 2 Dec 2026; production does the same, cutover
  checklist). A scheduled flow's start time is read in org time: the schedules run 00:30–01:30 Central, so `TODAY()` is the
  Louisiana date. Users' own time zones are Central too.
- UAT test data (from the 16–17 Nov 2026 end-to-end run): brand-new records created on screen, named
  `UAT <Area> <Role>` (UAT Stop …, UAT Fees …, UAT Staff …, UAT Signup …, UAT Portal …, UAT Rules …, UAT Page …,
  UAT Completion Student, UATTest New/Second Applicant). The UAT doc's "Test records" and "Set up your test records"
  sections list them and their portal logins. UAT runs on these, never on StopCodeTest records. Staff never delete
  licences or applications: test licences are set to Revoked, applications closed with Decide.
- Never use a delete-by-conditions element in a flow (Delete Records with filters): it faults when nothing matches.
  Look up the records, check the collection isn't empty, then delete the collection.
- Stop code test records in LSBC-Partial are named `StopCodeTest …` (a person, a salon, a school, and
  four Cosmetologist exams: national, practical, state and restoration).
  Reuse them; delete them before UAT data goes in. Phase 5 added `StopCodeTest Registrant`,
  `Registrant Two`/`Three` (signed up, with portal logins), `Registrant Four`/`Five` (left for UAT
  sign-up), `StopCodeTest Registrant Six` (signed up as new to the Board, no license), the establishments `StopCodeTest Portal Salon` and `StopCodeTest Braid Studio` and the school `StopCodeTest Portal Beauty Academy` (from the portal shop, facility and new school applications), `StopCodeTest Trigger`, `StopCodeTest CE Provider Current/Prior/Expired`, `StopCodeTest New Location Salon` (shop form test, BLA-0000000014; BLA-0000000015 is a reopening of StopCodeTest Salon), the school `StopCodeTest Fee Check Academy` (BLA-0000000016) and the Draft
  `StopCodeTest Texas License`. Portal test logins (`stopcodetest.portal@lsbc-partial.test`,
  `stopcodetest.trigger@…`, `jvasquez+lsbcreg*@journeyblazers.com`) can't be deleted: deactivate them.
- Staff-created Cases (15 Dec 2026, Jonathan): the Case page is Dynamic Forms, and Salesforce builds its New form from the page, so the layout's "Assign using active assignment rule" box never shows on New (the layout keeps it shown and ticked by default, Jonathan's choice, for any layout-based form). Instead `RecordTriggerCaseBeforeSave` sends every new Case with a person as owner to its queue: Type Complaint to Complaint Intake, anything else to General Inquiries; staff reassign afterwards to keep one. Cases that arrive in a queue (email, portal flows) are left alone. One Case record page, `CaseRecordPage` (`pagegen.py`), is the org default and the LSBC Licensing page; the org's three original Case pages are deleted (`manifest/destructiveChangesPost-2026-12-15-case-pages.xml`). Apply Address Change and Apply Name Change show only on a Case of that Type. A Case updated through the REST or sObject API (`sf data update record`, Data Loader, any script) is put back through the assignment rule unless the request sends `Sforce-Auto-Assign: FALSE`; no script in the repo writes Cases today, so add that header to any that will.
- Case intake (sandbox): Email-to-Case routing address `jvasquez@journeyblazers.com` (Origin Email);
  test by emailing its Salesforce inbound address from another mailbox. Acknowledgements send from the
  verified org-wide address `jvasquez+lsbc@journeyblazers.com`: Salesforce rejects the routing address
  as a sender. Default Case owner is the General Inquiries queue. These are org settings, kept out of
  `force-app`; production uses LSBC addresses. Deliverability must be All email to test acknowledgements.
- Manager licences belong to the shop, as in CLOSE (no person holds one), so no hold checks a manager's own
  operator licence; the shop form checks the manager's licence number instead. Code 16 (no manager) is
  staff-set, not automatic: managers are recorded only on inspection visits.
- Violations: the `FeeSchedule` `Violation` row must exist or a violation can't be saved. Violation
  and complaint test records sit on the `StopCodeTest` accounts and Cases `RoutingTest …`,
  `ComplaintTest …`, `E2CTest …`; delete them with the stop code test data.
- Portal (site LSBC LPI, `/LPI`, Licenses & Permits theme): every flow a guest runs is set to
  "Override default behavior and restrict access to enabled profiles or permission sets"
  (`isAdditionalPermissionRequiredToRun`) and then granted to the guest profile `LSBC LPI Profile`
  in its flow access. Images in HTML blocks use `/sfsites/c/resource/<StaticResourceName>`, one
  static resource per image: the block prefixes the page path (`/LPI/s`), so `/LPI/...` doubles.
  Check the published site with headless Chrome (`--dump-dom`, `--screenshot`) after publishing.
  To drive forms as a portal user, open the org's frontdoor URL, then
  `/servlet/servlet.su?oid=<org>&sunetworkid=<network>&sunetworkuserid=<user>` (Log in as). Screen inputs carry
  the flow field's API name in `name`. A local HTTP control server is blocked; use one-shot puppeteer scripts.
- Sign up has two paths, both behind reCAPTCHA: a licensee (license number, last name, ZIP) gets a login at once;
  someone new to the Board (what they are signing up to do, name, date of birth, contact details) gets a person
  account with `PortalSignUpStatus__c` Pending Approval and **no login** (unless the same name and date of birth is
  on file or the email is already a username). Staff approve or decline with Review Portal Sign-Up
  (`ScreenFlowAccountReviewPortalSignUp`, `portalsignupreview.py`; block `PortalSignUpApproval`: Front Desk, Front
  Desk Supervisor, Program Manager); approving calls `PortalUserRegistration`, which inserts the user directly
  outside the portal (the portal's welcome email sends the password link), in its own transaction; a spam decline
  deletes the account if nothing is attached (the flow runs without sharing for that). (LSBC via Jonathan, 2 Dec 2026.)
  Guest-created accounts belong to the site's guest record default owner, the LSBC Automation user (must have a
  role). A flow screen field's validation runs only when the field has a value: make a conditionally required box
  visible only when needed and required, not a validation rule.
- Portal users get the permission set group `PortalLicenseeAccess` (`PortalLicensee` +
  managed `force__DocumentChecklist`), assigned by `RecordTriggerUserAfterSave`. Without
  Document Checklist, a portal file upload to a checklist item fails ("insufficient access rights
  on entity") even with full record access.
- Every document a form asks for is a document checklist item (with its own document type and category),
  uploaded through `Subflow: Document Checklist Upload` / the `documentChecklistUpload` LWC. Never a plain file
  upload on a screen, and never files attached to another record by the flow (Jonathan, 16 Nov 2026).
- Document checklist items: `IsRequired` can only be set on create (replace the item to change it),
  and `AccountId` can't be set at all. Each item is filed under its document type's
  `DocumentCategory` (links in `documentCategoryDocumentTypes/`). Portal uploads go through the
  `documentChecklistUpload` LWC in `Subflow: Document Checklist Upload`. Documents that reach the Board by mail
  or straight from another state or company are flagged `IsSentToBoard__c` (the template puts the item in the Sent to the Board
  category; the subflow ticks the flag and files the item under its usual category): the portal shows them without an upload and doesn't wait for them; staff upload them on arrival. A file can't be deleted while
  it is linked to a checklist item, nor the item while it has a file: delete the
  `ContentDocumentLink` first (`scripts/apex/DeleteRegistrantThreeTestApplications.apex`).
  A checklist item holds one file (platform rule, admin included). A row takes more through extra items
  (`PrimaryChecklistItem__c` = the original item's Id, optional, same type and category), made by Add another file
  (`DocumentChecklistUploadController.addFileSlot`); the checklist trigger copies the original item's Accepted or Rejected
  status to them (and `PrimaryItemStatus__c`), rule `StatusEditOnlyThroughPrimaryItem` blocks reviewing them directly, and
  only an original receipt item records a payment. Files can be removed until Accepted (`removeFile`: portal users their
  own, staff any; own files deleted, others' and returned ones moved to the application). A returned item keeps its file
  until the applicant uses Replace file; only a file added after the return counts as a new upload (component and
  `SubflowDocumentChecklistUpload`) (Jonathan, 23 Nov 2026).
  Portal users can't attach files to `PersonDisability`, even as owner.
- Portal forms write nothing to the application objects until the applicant certifies. Each form
  creates a draft (`PreliminaryApplicationRef`, Application Type = target object) at the start; its
  documents sit on checklist items under the draft, and `SavedApplicationUrl` holds
  `/LPI/s/continue-application?guid=<$Flow.InterviewGuid>` to find the paused form again. On
  Certify the form creates the real records and `Subflow: Preliminary Application Transfer` moves
  the checklist items and marks the draft submitted; the form deletes the draft after payment.
  Save for later is flow pause (org setting `enableFlowPauseEnabled`, in `settings/Flow`); screens
  that allow it get the 30-day message from `flowkit.PAUSED_TEXT`. My Applications lists saved forms
  (`ScreenFlowIndividualApplicationResume`); Continue opens `/continue-application?interviewId=`,
  where the Aura `flowResume` component resumes it. `Subflow: Preliminary Application Discard`
  deletes a draft; the nightly `PreliminaryApplicationReferenceScheduleExpiredDrafts` (01:15) runs it
  after 30 days untouched. A form start discards at most three abandoned drafts (`IsTheDiscardLimitReached`): discarding
  14 in one go passed the 100-query limit. New forms follow the same pattern.
- Document checklists (19 Nov 2026, Jonathan): each form's checklist is an Action Plan template (Setup > Action Plan Templates), not a CMDT
  (`ApplicationDocumentRequirement__mdt` is retired). Templates only: `SubflowDocumentChecklistGenerate`
  (`scripts/generators/checklistgenerate.py`) reads the latest Final version and creates the items itself; no ActionPlan records
  (a `PreliminaryApplicationRef` refuses an application's template, and applying needs no licence this way: a portal user
  without the Action Plans PSL was tested). Template Unique Name = record type part (after the dot) + licence type, or +
  path + type, or + type, or alone, spaces removed, most specific wins, compared ignoring case (a SOQL filter on UniqueName is
  case-sensitive, so the flow reads all published templates). The Name (spaces and punctuation removed) counts too, and of equally
  specific published templates the newest wins: a published template can't be edited and has no New Version (checked 19 Nov 2026
  with the ActionPlans permission set), and Clone gives a generated Unique Name, so an admin clones, edits and publishes the clone,
  then deactivates the old one. A Draft template is ignored. Template metadata stores document type and category as record Ids, so
  templates are data: `python3 -I scripts/actionplans/load_templates.py [--target-org]` loads missing ones from
  `data/actionPlanTemplates/DocumentChecklists.csv` and publishes them; existing ones are left for the admin. A Final
  template can't be deleted (set it Obsolete first). Template editors need the Action Plans PSL (`ActionPlans` permission set).
- CLOSE migration (the Board's legacy system): load scripts in `scripts/migration` (see its README).
  Work only from the de-identified copy `../LSBC-Migration/extract/lsbc_deid.sqlite`, where every
  SSN-shaped applicant ID and certificate number is a mock starting `000`; never open the raw export
  (Shield isn't on yet). The sandbox-only field `Contact.MockSocialSecurityNumber__c` lives in
  `sandbox-only/`, outside `force-app` and `package.xml`: never deploy it to production. Load files
  go in `../LSBC-Migration/load`; refuse any with a nine-digit value outside the `000` range.
- `force-app` holds only metadata this project owns. A full org retrieve sits in `reference/`
  (ignored by git) for lookups. Copy a file into `force-app` only when we change it.
- Phase 6 staff tools (app LSBC Licensing, console): the record pages and the Phase 6 screen flows are
  generated by the scripts in `scripts/generators` (see its README): edit the script, rerun, deploy. Pages share one format; a standard related list shows only if it is on the page layout, a dynamic one (`DYN` in `PAGES`, lookup columns without `Id`) doesn't need it. Person Examinations and Person Disabilities can't be added to the Person Account layout, so they are dynamic lists. A dynamic list shows no New button unless the page sets it (a fifth item in the `DYN` tuple, `['New']`, written as `actionNames`). Salesforce never shows New on a person account's Licenses (`BusinessLicenses`, Organization) list, even when set, so licences are added with the `Account.NewLicense` header action (person and business). Person Language can't be a related list anywhere (layout or page, Account or Individual), so `Screen Flow: Account Person Languages` (`scripts/generators/languages.py`) shows languages on the same tab (`('FLOW', name)` in `PAGES`; deploy the flow before the page). `pagegen.py` takes an optional object list (`… <out> <describe dir> Account`). Compact layouts are each object's default; a Person Account compact layout lives under `objects/PersonAccount`, not Account. Flow
  status picklists use API values (`RegulatoryTrxnFee.Status` is `DUE`, `PARTIALLY_PAID`, `PAID`).
  Reports created through the Analytics API default to "my records" (`<scope>user</scope>`): set
  `organization` before deploying. Business License Application Status Denied was added in Setup on 16 Dec 2026 (all three
  record types; production needs the same step): Decide sets refusals to Denied on both objects; Canceled means withdrawn.
- Fee Schedule rows are `<License type> <Fee>` (Renewal, Late Fee, Initial, Duplicate License, Affidavit) and
  `Violation <Shop|School|Operator|Instructor|Special Permit>`; flows fall back to the generic row and link each
  item to its fee code Product. Continuing-education attendance is a Training Course Participant with Entry Type
  Continuing Education (Training Course `Continuing Education`, one offering per CLOSE seminar): stop codes skip it.
- Payments: online payments are Elavon (link out with `$Label.ElavonPaymentUrl`, receipt uploaded; PayStar dropped 23 Nov
  2026; the old `PayStarPaymentUrl` label stays in LSBC-Partial only because old flow versions use it; so does
  `PortalReciprocityAttestation`, retired 1 Dec 2026 when the fraud disclaimer footer took over its wording. A labels retrieve
  brings both back: remove them from `force-app` again). Record Payment (Account) for mail and counter; accepting a Payment Receipt checklist item
  creates the Card payment (`SubflowPaymentReceiptPaymentCreate`, one per receipt via the unique
  `ChecklistItem__c`). No cash, no deposit number. When Record Payment leaves an application's fees (and those of the
  applications certified with it) fully paid, it links the payment to the open receipt item and accepts it, so no Card
  payment follows and the portal stops asking for a receipt.
- Inspection Visits (4 Dec 2026): Visit opens only with the user permission Manage Industries Visit (Industries Visit licence). `security.py` puts the set `InspectionVisitAccess` (licence `IndustriesVisitPsl`, that one permission, no object access) in the group of every desk that reads Inspection Visit (Front Desk, Front Desk Supervisor, Program Manager, Inspector); each of their users needs an Industries Visit seat (Phase 7). Never add the managed `force__IndustriesVisit` to a desk group: it also gives edit on Account, Contact, Product2 and Action Plans.
- Stop codes for staff: Record Alerts need `force__IndustriesServiceExcellence` plus the Industry Service Excellence licence
  (Phase 7 seats); the OmniStudio alert card is admin-only. Every desk sees the Account Stop Codes tab through
  `ScreenFlowAccountStopCodes` (`scripts/generators/stopcodes.py`, runs as the user; a desk without access gets a plain message).
- Portal form endings: a portal form's last screen has no Finish (Finish restarts the form) but a same-tab link styled
  `lsbc-button`, Back to My Applications (`/LPI/s/view-license-permit-status`). Generated forms get it from `F.screen()` in
  `schoolforms.py`; the nine hand-maintained Apply forms send staff (`forB_IsStaffEntry`) to the original screen with Finish and
  portal users to a `<Screen>Portal` copy. Every portal link to another portal page carries `target="_self"` (flow rich text
  opens links in a new tab otherwise). The guest forms (File a Complaint, Sign Up) end the same way with Back to Home (`/LPI/s/`)
  (Jonathan, 20 Nov 2026).
- My Applications and Fees lists: `ScreenFlowIndividualApplicationStatusList` (label My Applications List, input `varT_ListName`
  Submitted, Returned or Fees). System context, because the portal licence can't query Business License Application even with
  Read; every lookup is filtered by the user's own person account or contact. The site files in `force-app` differ in format
  from a retrieve: to change one portal page without pushing others, retrieve the site, edit, deploy from that copy, and keep
  the repo file in step.
- Phase 6 test records: `IA-0000000033` (approved new licence `TEST-C-1001` for StopCodeTest
  Licensee, which now has a date of birth), `IA-0000000034` (renewal of StopCodeTest Registrant
  Cosmetologist, now to 2028-03-01; StopCodeTest Registrant has a date of birth), `StopCodeTest
  NameChange` (now StopCodeTest / Renamed Smith, ended name change stop code, licence `TEST-C-1002`),
  payments `PAY-000005` to `PAY-000009` (`PAY-000006` refunded), `IA-0000000096` (approved duplicate
  of SCT40003, paid) and `IA-0000000108` (approved temporary permit `TEST-TP-1001` for StopCodeTest
  Registrant Six, paid), and letter PDFs in Files on
  `IA-0000000003`, `StopCodeTest School` and `BLA`/Account test records. Delete them with the other
  StopCodeTest data.
- Licence numbers (William, 18 Nov 2026): a person's number is CLOSE's `APPLICANTS.OLD_CERT_NBR_NUM`, a
  counter plus the birth month and day (MMDD), shared by all their licences. It lives on the person as
  `Contact.CertificationNumber__c`; Decide issues it from `CertificationNumberCounter__c` (auto-number = the
  counter; set its next value at cutover from CLOSE's last). `BusinessLicense.Identifier` is unique, so a person's
  licence's License Number is `<number>-<RegulatoryAuthCode>` (`1846410407-C`); lookups by number match it or
  `<number>-*`, with or without the L printed in front (L1846410407). Establishments (William, 19 Nov 2026): salons,
  threading and alternative hair design facilities get their own number, `Account.CertificationNumber__c`, from
  `EstablishmentNumberCounter__c` (auto-number `77{0000000}`, starting above the highest CLOSE number, 779947960);
  their licences, manager licence included, are `<number>-<code>`. CLOSE's salon number is `SHOPS.OLD_SHOP_ID`
  (`CERT_NBR_NUM`, the shop key, is usually the owner's applicant ID or a tax ID: never load it). Schools keep a typed
  number. The 9-digit person numbers are generated, not SSNs (William): the de-identified copy masks them, so
  `scripts/migration/extract_certification_numbers.py` reads the raw export once (counts only) and writes the checked
  ones to table `CERTIFICATION_NUMBERS` in the copy; `build_certification_numbers.py` loads from it and refuses any
  nine-digit value not in it. 35,451 people and 7,385 establishments loaded. `LegacyCertificationNumber__c` is kept,
  unused. Running `decide.py` resets the Decide flows' run mode: rerun `security.py` (or restore
  `SystemModeWithSharing` and the run restriction) before deploying them. Test person: `UAT Number Applicant` (1846410407, IA-0000000205/206). Student licence (16 Dec 2026, Deborah): Decide
  issues the L licence on every approved Student Registration (no expiry when the type has no Term Length); the National Exam and
  No Show forms and the staff completion form (`newlicensure.py`) take its number with or without the L and must match the
  student's L licence (`student_license_rule` in `schoolforms.py`). A student with no approved registration can't use those forms. The Renewal form (staff and portal,
  hand-maintained) never offers the L licence for renewal (`GetStudentLicenseType`, decision `IsItAStudentLicense` after
  `SetLicenseChoice`), but keeps it in the Duplicate list (16 Dec 2026).
- Licence printing: Print Licenses (list view Licenses Ready to Print) opens `LicensePdf` on the LBC-19 three-part
  stock; the licence page's Print License button (`LicensePdfRecord`, one licence) and Mark Printed action show only while Ready to
  Print is ticked (16 Dec 2026). Both pages render component `LicenseSheets`; a `renderAs="pdf"` page's styles must sit in `<head>`
  (`part="style"`) or the PDF loses its layout; positions in inches in the component, nudged with `dx`/`dy`. Governor: custom label `LicenseGovernorName`.
  The stub's wallet card carries the photo, name, type, number and expiry (17 Dec 2026; blank before), positions in `LicenseSheets`, to be
  checked on blank stock; a $25 wallet duplicate waits for the Board. Photo (17 Dec 2026, Erin): Apex `LicensePhoto`, the newest Accepted
  Photo of Applicant image (jpg/png/gif) on the holder's Individual Applications or Cases, shown through the file's THUMB720BY480 rendition URL
  (renders in the PDF for staff and portal users; the PDF renderer ignores max-width/max-height, so the box sets width and clips); none prints
  "No photo on file" (`LicenseNoPhotoOnFile`; Print my license adds `PortalPrintLicenseNoPhoto`; both English, in `SKIP_LABELS`).
  `SubflowDocumentChecklistGenerate` leaves the Photo of Applicant off Renewal and NewLicensure checklists when the person has an accepted photo
  or a non-Rejected photo item made in the last day on a Case or an application not Denied or Canceled (several renewals together), or `varB_LeaveOutPhoto` (staff paper entry; the Renewal and
  New Licensure forms pass `forB_IsStaffEntry`); the Renewal form shows its upload step when the draft has a photo item. Portal Update My Photo
  (`ScreenFlowCasePhotoUpdateRequest`, `photoupdate.py`, `/update-my-photo`, linked in the My Licenses intro) makes a Case Type Photo Update
  (template `PhotoUpdate`); `RecordTriggerDocumentChecklistItemAfterSave` closes it when its photo is accepted.
  A returned photo is replaced on the same Case: the form opens on the open Photo Update Case's upload when its item is Rejected,
  and shows a waiting message while it is pending (no second Case). Photo items take JPG/PNG only (`PHOTO_FILE_TYPES` in
  `DocumentChecklistUploadController`, picker and server; note `PortalPhotoUpdateFileTypes`); the general limit line (`DocumentUploadFileLimit`) is shown by the upload component only when a row isn't a photo row (`disclaimer.py` keeps it out of `forT_Intro`) (UAT D-162, D-163, 17 Dec 2026). The licence carries the Verify License QR code, drawn server-side by Apex `QrEncoder`,
  shown while `LicenseQrSetting.Default.IsEnabled__c` is ticked (on since 16 Dec 2026; production needs it ticked too).
- Paths (Jonathan, 23 Nov 2026): `scripts/generators/paths.py` writes `pathAssistants/` (Individual Application and
  Business License Application per record type, `BusinessApplication<RecordType>` because Path names and labels are at most
  40 characters; Case, Public Complaint, Violation), and `pagegen.py` puts the Path under the header (`PATH_OBJECTS`).
  `recordTypeName` is the bare record type name, or `__MASTER__`. Document Checklist Item, Business License and Regulatory
  Trxn Fee can't have a Path. Final application statuses go through Decide only (`StatusFinalOnlyThroughDecide`: the
  status may change to Approved, Approved with Conditions, Denied or Canceled only in the save that changes Approved Date or
  Decision Reason). Draft is unticked on the Individual Application record types so the Path doesn't show it.
- Staff Home (`LSBCLicensingHomePage`, template home:desktopTemplate, `scripts/generators/homepage.py`): one page for every
  desk (Home pages are assigned by profile, and all desks share one). Each card shows only with its custom permission
  `Home<Card>`, held by a permission set of the same name that `security.py` puts in the desk groups from the access matrix's
  Home Page tab, and in the admin group. Add a card: a row on that tab, an entry in `homepage.py`, rerun both (4 Dec 2026).
  Work queues, money and the dashboard in the main column; Open Stop Codes, tasks and events in the right-hand `sidebar`.
  A list view's record type filter field is `RecordType` (value `IndividualApplication.Renewal`); `RECORDTYPE` and
  `RecordTypeId` are refused.
- Field history: `scripts/generators/history.py` (FIELDS per object, at most 20; never the SSN or date of birth)
  writes `trackHistory` (a minimal field file for standard fields) and `enableHistory`; record pages' History tab
  is field history (`pagegen.py`). Person `__pc` fields can't be tracked through metadata: tick Home Parish,
  Certification Number, Maiden Name in Account Set History Tracking (sandbox and production). Person Other Address
  can't be tracked. Document Checklist Item has no History list on a page. Case is at its 20-field limit. The History
  tab shows only if the object's page layout has the history related list (`RelatedEntityHistoryList`): add it to
  the layout of any object that gets history.
- Address change (person accounts only): portal `ScreenFlowCaseAddressChangeRequest` (`/change-address`) opens a
  Case (Type Address Change, General Inquiries) with `Requested*__c` fields and a Proof of Address checklist item;
  staff run `Case.ApplyAddressChange` (`ScreenFlowCaseApplyAddressChange`), which updates the mailing address,
  stamps `AddressChangeAppliedDate__c` and closes the Case. Both from `scripts/generators/addresschange.py`.
- Portal search: none. The header and hero search boxes are removed (Jonathan, 16 Dec 2026): an Aura site's search finds only
  Knowledge and Discussions, never the portal's own pages or forms. `portaltheme.py` keeps them off.
- Portal look: `scripts/generators/portaltheme.py` writes the theme CSS, footer, home page, header/hero settings and
  branding set from `scripts/generators/portal/` (theme.css, footer.html, home.html, news_collection.json). Edit
  there, rerun, deploy `experiences/LSBC_LPI1` and the `Portal*` static resources, publish. Anything changed in
  Experience Builder must be retrieved and copied back there first, or the next run overwrites it. Colours are
  the Board's (19 Nov 2026; page lightened and logo made black 20 Nov 2026): page `#E4E9F0`, icons `#4A4D78`, ink `#111111`,
  links `#091580`, no gold. Masthead and login logo `PortalLogoBlack` (`PortalLogoNavy` kept, unused). Salesforce's
  standard password pages (Change Password, opened from the welcome and reset emails) aren't Builder pages: they take
  `networkBranding/cbLSBC_LPI` (page colour, `#111111` buttons, `PortalLogoBlack`; 4 Dec 2026), not `portaltheme.py`.
  On a phone (16 Dec 2026) a guest's masthead has two rows (menu and logo; then language, Sign up, Log in), keyed on the Log in
  button with `:has()`; logged-in users keep one row. Board News lists its six documents full width with no carousel controls:
  the carousel's `slidesToShow` has no phone setting, and changing slide widths breaks its paging.
  Menu (17 Dec 2026): 28px before each item, no flex gap, `safe center` (the component counts item widths, not a gap; plain centring cut
  off Home at the left); at 1280px English shows all but Forms & Resources and File a Complaint, Spanish and Vietnamese the same.
  Every page and panel is the page colour, login pages and form panels included; only the home hero and footer are black. Fonts from
  `PortalFonts`. Icon links carry `?v=2`: raise it when the icons change, or browsers keep the old ones.
- Board Documents and Publications (portal home): enhanced CMS workspace LSBC Portal Content, channel LSBC LPI
  (added in Workspace Settings > Channels: a channel can't be created by API). Items are CMS Documents (PDFs),
  not News: an Aura site's CMS detail page takes only Document or Image. Manual collection Board Documents and
  Publications (portal Experience Workspaces > Content Management > Collections; UI only), shown by the
  `forceCommunity:dynamicCollection` in `news_collection.json`. Samples: `data/cms/samples`, loaded and published by
  `scripts/cms/load_portal_news.py` (multipart upload). Guests see published CMS content through the Network's
  `enableGuestFileAccess` (Jonathan, 19 Nov 2026). A card's title opens the PDF itself in a new tab: the tile
  layout's `defaultLinksOverrides` sets `title.linkURL` to `{!CurrentItem.source.url}` (the site prefixes `/LPI`). The
  Document Detail page (`/cms-document`) shows only the title: the standard detail component can't show a Document's
  file. Old News items and collection are unused leftovers. Spanish and Vietnamese (1 Dec 2026): the workspace has both languages (added by
  Jonathan in its Settings); each Document gets a variant per language with the translated title and the same PDF, from
  `translations.py cms` (sheet rows `CMS.<url name>.title`; variants via `POST /connect/cms/contents/variants` with
  `managedContentKeyOrId` = the content key, not the 18-character id; then publish). The cards' "PDF download" tag is
  inside the collection's `config`: its rendition carries the whole config as a JSON string.
- Application Type (`IndividualApplication`/`BusinessLicenseApplication.ApplicationType`, one shared standard picklist)
  takes new values only in Setup: a deploy that lists them in the field file succeeds but ignores them. Add them on
  the field's classic page (`/setup/ui/picklist_masteredit.jsp?tid=0iT&pt=386`, record type boxes unticked), then
  deploy the record types that use them. Production needs the same step (Deployment Manifest). School forms values
  (19 Nov 2026): Transfer, Additional Training (Student Registration record type); National Exam, National Retake,
  Practical and State, Practical and State 1400 Hour, Exam Retake, No Show (Examination record type).
- School forms (`scripts/generators/schoolforms.py`, pages `/student-enrollment`, `/contractual-fees`, `/transfer-hours`,
  `/relinquish-hours`, `/notice-of-termination`, `/activity-hours`, `/exam-application`, `/instructor-roster`, `/my-school`;
  owners' `/my-businesses`): filed by an active School Administrator; a form about a student starts from the school's
  students (Student Registration applications on its course offerings). The student is never shared to the school:
  the forms run in system context. A student the school adds is owned by the school's owner at the Board. Where the
  paper has the student's signature, the School Administrator certifies the student signed it (Jonathan, 19 Nov 2026).
  The forms' own documents come from the templates named after the form (`StudentRegistrationContractualFees`,
  `StudentRegistrationTransferHours`, `StudentRegistrationRelinquishHours`), put on the student's latest registration;
  each exam type has its own template (`ExaminationNationalExam`, …). Test school: UAT Fees School (UAT Portal Licensee is its School
  Administrator), student UAT Enrollment Student (IA-0000000209 enrollment, IA-0000000210 exam retake).
- A screen radio or checkbox group returns its choice's *label* in formulas and decisions, not its stored value: give
  choices the same label and value, or test the label.
- Hours entries (`TrainingCourseParticipant.EntryType__c`): Termination (End Date = last day attended, no hours) and
  Continuing Education are skipped by every stop code query and trigger; Activity (field trips, workshops, shows,
  community service) counts as hours. Licence type Student Registration (code L, data) has no term until the Board
  says how long a registration lasts.
- School list (3 Dec 2026, Jonathan): the Board's 2026 list of licensed schools (lsbc.louisiana.gov `Board/School/LSBCschools.pdf`,
  the file Kiwan sent 16 Nov) plus Deborah's 16 Nov answers is `data/schools/SchoolPrograms2026.csv`, loaded by
  `python3 -I scripts/schools/load_school_programs.py [--target-org] [--dry-run]` (safe to rerun): one Course Offering per approved
  program with `ApprovedHours__c`; offerings the list doesn't approve get an End Date (date-time), never a delete. Find a School
  (`ScreenFlowAccountSchoolDirectory`, hand-maintained since its choice conversion) lists only schools with
  `Account.IsListedInFindASchool__c` (load ticks the 45 public ones; Louisiana Academy, on the printed list, is closed and left out; Decide ticks it on a new School licence, code `SC`; staff untick
  closed schools) and only current offerings with hours above 0. Its program choices show Instructor and Shampoo Permit for the
  courses `Teacher` and `Shampoo Assistant` (`forT_SProgramValue` returns the course name). Blow Dry Technician: licence type `BD`
  and Training Course (seed data), Fee Schedule V8 rows at $35, fee codes TM (initial) and TN (renewal); product TO (late fee) exists but has no matrix row until LSBC gives the amount. The exam application form's licence list follows
  the paper form and has no Blow Dry Technician (a Board field-mapping change). My-Le's Beauty College is closed (16 Dec 2026): its offerings are end-dated, and rule
  `CourseOfferingCurrentForRegistration` refuses a student registration on an end-dated offering; Student Enrollment lists only open ones (no End Date, or one still ahead: a filter on End Date blank alone hid every
  program with a future end date, fixed the same day).
- Public result cards (`publicSearchResults`, Find a School, Look Up a License, Verify License): flows pass the cards as JSON text. Flow
  formulas can't match a line break (`"\n"` is literal), so a two-line street broke the JSON and showed a count with no cards (15 Dec 2026);
  the component joins raw line breaks with ", " before parsing. Find a School searches by Program or by City (`S_SearchBy`), not both.
  My Licenses (QR codes) is its own page `/my-licenses`, in the main menu after My Applications (17 Dec 2026) and the profile menu, not a tab on My Applications.
  Find a School cards (17 Dec 2026): the card JSON carries `details` (address, email, website, programs, staff); View school
  details opens them in the same card, which then spans a full row of its own (closed cards in a row stay one height,
  phone or not; no turn animation; Jonathan, 17 Dec 2026); Back to summary closes them (hidden side `inert`, not laid out). Public
  email is `Account.PublicEmail__c`; instructors (Instructor relations) show only while `PortalSetting__mdt.Default`
  `ShowSchoolStaffOnFindASchool__c` is ticked (ticked in the sandbox with seven `(Demo)` instructors and demo emails on three Baton
  Rouge schools: sandbox only). Print my license (portal): `LicensePdfPortal` / `LicensePortalPdfController` (without sharing so a
  hidden hold still stops printing), only the signed-in person's own current licence with no active stop code.
- Letters (17 Dec 2026): signed by the generating user (`LetterTemplate__mdt.SignatureStyle__c` Full Name or Initials); Returned
  Mail reasons are `LetterReason__mdt` records (William edits them in Setup); the screen sends the ticked reasons' labels, which
  `LetterPdfController.tickedReasons` matches on DeveloperName or ReasonText. The letterhead keeps the Sunbelt Court address.
- Exam results by school (17 Dec 2026): `PersonExamination.School__c` set by `RecordTriggerPersonExaminationBeforeSave` (latest
  application on the school's programs); `IsPass__c`/`IsFail__c` for the Exam Results reports; portal `/exam-results`
  (`ScreenFlowPersonExaminationPortalResults`, School Administrators). `scripts/migration/backfill_exam_schools.py` fills migrated
  results after the exam load.
- Portal renewal of several licences (17 Dec 2026): one payment page and one Payment Receipt item per renewal application
  (`varR_PayApplications` loop in the Renewal flow, `varT_Heading` on `SubflowApplicationPayment`); a receipt pays the other
  applications certified with it only if they have no receipt of their own (`SubflowPaymentReceiptPaymentCreate`).
- Self-registration is the Sign Up flow page (`/sign-up`); the template Register page (`/SelfRegister`) is unused
  and kept (Jonathan, 19 Nov 2026).
- Demo fraud controls (30 Nov 2026, design 3.6): disclaimer label `ApplicationFraudDisclaimer` on every portal application
  screen (`schoolforms.py`; `scripts/generators/disclaimer.py` patches the nine Apply forms and the two subflows, safe to
  rerun after editing them); upload limit from labels `DocumentUploadMaxMegabytes`/`DocumentUploadAllowedTypes`, enforced
  by `DocumentChecklistUploadController.checkUploadedFile`; ID is one Identification row (`IdentificationDocument`, or
  `StudentIdentificationDocument` with Birth Certificate). Each file has its own type, chosen in its upload box before
  uploading and changeable beside the file until accepted, saved on that file's item (original or extra) in
  `IdentificationDocumentType__c` (Jonathan, 1 Dec 2026). A changed
  published template is replaced with `load_templates.py --replace <UniqueName>` (loads `<UniqueName>V2`, old one
  Obsolete). On Hold: `scripts/generators/onhold.py` (Place On Hold, Release Hold, the 30-day schedules); the portal login
  is deactivated by Apex `PortalLoginDeactivation` (future), because the application triggers can't take a Run
  Asynchronously path (formula start conditions). Status value On Hold is added in Setup (both objects, 30 Nov 2026). After 30 days On Hold an Individual Application is Denied (Jonathan: they failed to come in), a Business License Application Denied too (16 Dec 2026). A student's Identification files must include one that shows the date of birth (not only the Social Security card): the
  controller sets `identificationProblem` and the component's `validate()` stops Next.
  Salesforce generative AI needs Data Cloud, which LSBC won't buy (30 Nov 2026): instead Apex `DocumentFileCheck` (queued after each upload passes the limit) reads the file's hidden details and sets `AuthenticityRisk__c` High (AI tag, or a JPG/PNG/PDF whose bytes aren't that kind of file), Medium (editing software), Low, or Not Checked (receipts, files over 4 MB, the queueable's 12 MB heap). List view Documents Flagged for Review. Don't propose a paid ID verification service: it needs state procurement.
- Portal languages (Jonathan, 1 Dec 2026; design 3.7): English, Español, Tiếng Việt, before go-live, portal only (emails,
  letters, licences, data and staff screens stay English), chosen by the applicant: header language selector
  (`forceCommunity:languagePicker`, added by `portaltheme.py`), Sign Up's optional language (label `PortalLanguageCode`
  translated `es`/`vi` tells the flow the page language: text templates in screen flows can't be translated), and
  `/change-language` (`ScreenFlowUserChangeLanguage`, profile menu Language / Idioma / Ngôn ngữ). All portal text is one
  sheet, `data/translations/PortalText.csv`, kept by `scripts/generators/translations.py` (`extract`, `build` → Translation
  Workbench files, `site <bundle>` → component renditions in the site bundle, `menus` → `NavigationMenuItemLocalization`
  data, rerun after any menu deploy). A translated radio or checkbox hands the flow its *translated* label: after any
  portal flow change run `choicevalues.py` (`forT_<Field>Value` = English label; logic and saved values use it; visibility
  compares with the choice resource), then `translations.py extract`. A picklist choice set does the same once the field's values are translated ("Sí", tested 2 Dec 2026), so portal choices that
  need translating are flow choices (`picklistchoices.py`, rerun before `choicevalues.py`); never translate a field's picklist values. Record lists (Look Up a License's and the out-of-state licences step's licence types, Find a School's programs) are flow choices too, storing the English name and found by name: a new or renamed licence type or training course goes in that script. Look Up a License's results show type and status through those choices (`RESULT_TEXT`; a choice in a formula gives its translated label). Renew and Affidavit show licences as translated type and number, not the record name (`LICENSE_NAMES`; Affidavit's list is built in memory like Renew's). Application statuses and types show through labels `PortalApplicationStatus<Value>` / `PortalApplicationType<Value>` (`scripts/generators/portalvalues.py`: View Application and My Applications; a new Status or Application Type value needs its label added there) (Jonathan, 15 Dec 2026); licence type, document and fee names stay English. Never put English text a user sees in a flow
  formula, a subflow input (certification, no-show statement, heading: Translation Workbench doesn't translate those) or an
  Apex/LWC string: use a custom label (`{!$Label.X}`, or `$Label.X` as a subflow input's element reference). `schoolforms.py`
  swaps a display input's English for the label with that exact value (`label_ref`) and stops if none exists; its `page()`
  keeps a page's translations. A translation must be under 1,000 characters (split display texts), the
  address component's inputs other than `addressLabel` are default values (never translate them), and a component
  input's translation value needs `<value><stringValue>`. A screen box that needs a hint (placeholder) uses the standard
  Email or Phone component (`label`, `placeholder` translated; read as `{!Field.value}`): Sign Up's email and mobile do, and
  the mobile is required and checked as 10 digits (Jonathan, 1 Dec 2026). Translations deploy as add/replace only. A newly deployed version of a
  translated flow shows English until the es/vi translations are deployed again after it (2 Dec 2026). On an Aura site, a component's
  translation is `renditionMap` + `renditions` in its view JSON (what Builder's Import Translation saves). Check translations on the
  published site (`?language=es`/`vi`, or the selector): Experience Builder's preview shows Salesforce's own text translated but
  not our pages or menus.
- Staff app LSBC Licensing: image is content asset `LSBCSeal2026` (a deploy can't add a version to an existing
  asset, so new images get a new asset), header colour `#091580`.
- LSBC Automation (`lsbc.automation@lsbcpartial.sandbox`, 2 Dec 2026): a system user on a full Salesforce licence, role
  SystemAdministrator, the admin group's permission sets (all but CRM Analytics, whose Data Pipelines licence is used up) and
  Action Plans. It is the site's guest record default owner (`siteGuestRecordDefaultOwner` in `sites/LSBC_LPI.site-meta.xml`,
  sandbox username: change it for production) and is the Default Workflow User (Setup > Process Automation Settings, set by Jonathan 2 Dec 2026; no
  metadata type). Nobody logs in as it. An integration licence can't hold these licences or own Public Sector records.
- Decisions of 2 Dec 2026 (stories in `docs/stories/2026-12-02-decisions.md`, cutover steps in `docs/cutover/`):
  complaints start confidential (`Case.IsComplainantConfidential__c`; untick only when Closed / Resolved); File a Complaint has
  Google reCAPTCHA (`guestCaptcha` LWC, `GuestCaptcha` page, `GuestCaptchaVerification` Apex, protected `ReCaptchaSetting__mdt`
  record Default kept **blank in the repo**: the sandbox has Google's test keys deployed from a scratch copy, the real keys come
  from LSBC/OTS; never commit keys); refusal emails from Decide use the Lightning templates `ApplicationRefusalIndividual` /
  `Business` (public unfiled folder; Lightning templates can't go in the classic `LSBCPortalEmails` folder) and sender label
  `NoReplyEmailAddress`; Reverse Allocation (`reverseallocation.py`, Finance only via matrix block `AllocationReversal`; when the fee is owed again it returns the application's accepted Payment Receipt item as Rejected and clears `Payment__c.ChecklistItem__c` on its payments, so the new receipt records a new payment) and
  repeat refunds (`PreviousRefundsAmount__c`); Record Payment on a school lists its students' fees and can leave an application
  unpaid with an outstanding-documents task; portal My Holds (`portalholds.py`, labels `PortalHoldHowToClear<Category>`; at the top of My Licenses, `views/myLicenses.json`, since 17 Dec 2026) and
  My Payments (`portalpayments.py`, Fees page); new hours entries need a student registration
  (`RecordTriggerTrainingCourseParticipantBeforeSave`, skipped with custom permission `SkipHoursRegistrationCheck`);
  sign-up path on `Contact.PortalSignUpPath__c` (new-to-Board sign-ups then changed to staff approval, above); own addresses read only on applications (`SubflowApplicantDetails`).
  `FelonyConviction__c` and `LicenseObtainedByFraud__c` are deleted (LSBC-Partial, 2 Dec 2026, after discarding three saved
  reciprocity drafts and the old flow versions they held; `manifest/destructiveChangesPost-2026-12-02.xml` for any org that still
  has them). A field referenced by an old flow version, or a version held by a paused interview, can't be deleted. Deleting old flow versions
  through the Tooling API needs curl with the access token (`sf api request rest --method DELETE` fails).
- Document-kind dropdowns (15 Dec 2026, `PT-18`): any checklist item can ask what kind of document a file is. The choices are values
  of global value set `IdentificationDocumentType` (es/vi in `globalValueSetTranslations/`), the chosen one saved in
  `IdentificationDocumentType__c`. Which values an item offers is `DocumentChecklistItem.AcceptedIdentificationTypes__c` (semicolon
  list), copied by `SubflowDocumentChecklistGenerate` from the template item's **Comments** value: Action Plan template item values
  can only set standard checklist item fields (`ItemEntityFieldName` is a restricted picklist), so Comments carries the list and the
  item's own Comments stay for staff notes. CSV column `AcceptedTypes` in `data/actionPlanTemplates/DocumentChecklists.csv`; optional
  `ItemName` overrides the row name. No list on an Identification item = every ID type. The affidavit's certifications are one
  Certification item with three values; the NIC score report/certificate is the NIC Score Sheet item with two.
- Inspector routing (16 Dec 2026, `P2-01`, `PRE-01`): Workforce Scheduling Service Territories, one per parish, plus East and West
  Jefferson under a Jefferson Parish parent: `ServiceTerritory.Parish__c` (one Parish value), `PostalCodes__c` (comma-separated ZIP
  overrides), `RoutingEmail__c`; inspector name in the description. Source `data/serviceTerritories/InspectorTerritories.csv`, loaded by
  `python3 -I scripts/territories/load_service_territories.py [--target-org] [--dry-run]` (safe to rerun; creates Operating Hours
  `LSBC Office Hours`, which a territory requires). `Record-Trigger: Business License Application After Save` emails the mailbox when a
  New Establishment application (shop or facility) is first Submitted: active territory whose `PostalCodes__c` contains the site ZIP,
  then the one whose `Parish__c` is the account's parish, then label `InspectorRoutingFallbackEmail` (sandbox
  `jvasquez+lsbcinspectorfallback@…`, production tywanda.spland@la.gov). `InspectorTerritory__mdt` is deleted
  (`manifest/destructiveChangesPost-2026-12-16-inspector-territory.xml`; two obsolete trigger versions had to be deleted first). The org
  has one Workforce Scheduling seat, so the Workforce Scheduling Admin permission set isn't in the admin group; admins edit
  territories through their profile. Test records `StopCodeTest Routing West/East/Caddo/Fallback`, BLA-0000000052 to 055. The shop form stores the physical address in Site/Shipping
  and the mailing address in Billing. Sandbox mailboxes are `jvasquez+lsbcinspectorN@journeyblazers.com` (before-production list).
- Non-payable violations (15 Dec 2026, `CM-05`): `ViolationType.IsNonPayable__c` (the nine Unlicensed Operator types, ticked by
  `scripts/apex/ViolationTypesNonPayable.apex`) skips the fee in the violation after-save flow and creates a Task due in
  `HearingTaskSetting__mdt.Default.DueInDays__c` (30) for `AssigneeUsername__c` (blank = whoever saved the violation; set Tasha's
  username in Phase 7).
- Rule versions live now (15 Dec 2026): `EligibilityPermit` V3 (one temporary permit renewal; V2 inactive; the Renewal form's own limit
  is 1 too) and `EligibilityReciprocity` V3 (input `HasNicScoreReport`; V2 inactive, kept as its own version file).
- Parents: temporary permit applications and retakes point to their reciprocity application through the standard
  `IndividualApplication.ParentApplicationId` (no custom parent field). Retakes are Examination record type, Application Type Retake. One retake covers every exam
  ticked (national, practical, state: only those whose latest Person Examination result is a fail are offered), with an attempt each
  and a fee item each for practical and state (`Exams__c` lists them; 16 Dec 2026). The Retake flow is hand-maintained.
  Admins get the five Individual Application record types through `PublicSectorAccessAdminPSL` (without them an admin's update to
  Examination fails "invalid record type").
- Migration scope: `LSBC_SCOPE=all` (default since 15 Dec 2026) builds every CLOSE record; `current` builds the earlier current-only load.
  The full load isn't in LSBC-Partial yet: run it at full volume and check stop codes 5 and 15 before production.
- Portal HTML blocks refuse inline `<svg>`/`<path>` and an `<img>` `loading` attribute: icons are static resources
  (`PortalIconInstagram`). Home photos are static resources `PortalPhoto*`: Popular Tasks use Neill Corporation's salon interiors (`PortalPhotoStations`,
  `Mirror`, `Sink`, `Shampoo`, `Orchid`, 16 Dec 2026, no credit shown). 17 Dec 2026: the home hero is the LWC `portalHeroCarousel`
  (nine photos, 1284×480: `PortalCarousel01`–`06` salon photos, `07`–`09` spa photos from Erin, the moss wall and two marble sinks, cropped from portrait originals, added 17 Dec 2026; Erin sent all the photos LSBC has, no nail or pedicure ones; text and alt text are labels `PortalCarousel*`/`PortalHero*`), put in the
  `siteforce:lpiLayoutStarter` hero region by `portaltheme.py` (`put_carousel_in_hero`); Look up a license uses
  `PortalPhotoChairs` and the affidavit tile `PortalPhotoProducts` (`PortalPhotoSalon` and `PortalPhotoSink` deleted). `PortalPhotoSchool` is the home page's
  Find a School tile only; the Find a School page has no photo (Erin; removed in Builder 17 Dec 2026). `translations.py` treats an HTML block with alt text as translatable.
- Working notes: the sf CLI's "Missing message metadata.transfer:Finalizing for locale en_US" is cosmetic; read the result with
  `sf project deploy report --job-id <id>` (or deploy `--async` and poll). When adding elements to a flow file by script, keep the
  top-level elements grouped and in alphabetical order by tag, or the deploy fails ("invalid at this location"). When other work
  may deploy the site at the same time, deploy a page change from a freshly retrieved copy of the site, not the repo's
  `experiences/LSBC_LPI1`, then mirror the files into the repo and run `translations.py site`.
