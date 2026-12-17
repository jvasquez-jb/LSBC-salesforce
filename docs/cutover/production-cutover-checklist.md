# Production cutover checklist

Steps for the build team and LSBC's administrator when the LSBC build moves to production, and before UAT users get access to LSBC-Partial.
Started 2 Dec 2026 from the decisions Erin and William made that day. The metadata steps themselves are in the LSBC Deployment Manifest; this list covers the settings, users and data around them.
Tick each item when done and note who did it.

## Before UAT users get access to LSBC-Partial

- [ ] **Mask or reload the sandbox data.** Real CLOSE data (names, addresses, dates of birth, no social security numbers) has been in LSBC-Partial since 10 Nov 2026. Erin and William agreed on 2 Dec 2026 to keep it for the build, limited to the named build team, and to mask or reload it before UAT users get access.
- [ ] **Review active users.** On 2 Dec 2026 the active staff users were Jonathan Vasquez, Lila Logue and Manasvi Iyengar (build team), William Bunch (LSBC administrator), and the system user LSBC Automation. Tim Owens' user is deactivated, and his Salesforce licence is now used by LSBC Automation. Confirm that no one outside the named team, and no offshore resource, has a login before UAT users are added.
- [ ] **Time zone.** The org default is America/Chicago (Central). Check that every UAT user's own time zone is America/Chicago (Setup > Users, Time Zone column).
- [ ] **reCAPTCHA keys.** Sandbox testing uses Google's test keys. Use the real keys for UAT once OTS supplies them (see below).

## Users and licences (Phase 7 order)

- [ ] **Action Plans seats: 3.** William Bunch, Erin Marceaux and the LSBC Automation user, so they can edit document checklist templates and have records assigned to them (Erin and William, 2 Dec 2026). Each needs an Action Plans permission set licence.
- [ ] **LSBC Automation user.** A system user that owns what no person should: records created by portal guests, Action Plans records, and automation run as the Default Workflow User. It needs a full Salesforce user licence, a role (it owns guest-created records), the Public Sector Access, Document Checklist and Action Plans permission set licences, and the admin permission set group without the CRM Analytics (Data Pipelines) set. Nobody uses it day to day; William holds the login, with multi-factor authentication. In the sandbox it is `LSBC Automation` (`lsbc.automation@lsbcpartial.sandbox`). It was proposed as an integration user, which can't hold these licences or own Public Sector records.
- [ ] **Order the licences for it:** one Salesforce user licence plus the Public Sector Access, Document Checklist and Action Plans permission set licences.

## Settings to set in production

- [ ] **Org time zone:** Setup > Company Information > Default Time Zone = (GMT-06:00) Central Standard Time (America/Chicago). Set it before any data load or scheduled flow is activated: every date rule and schedule reads "today" in this zone. Then set each user's time zone to America/Chicago.
- [ ] **Site guest record default owner** (PT-09): the LSBC Automation user (Jonathan, 2 Dec 2026). People who sign up as new to the Board create a person account owned by this user, and sign-up fails unless it has a role. Change `siteGuestRecordDefaultOwner` in `sites/LSBC_LPI.site-meta.xml` to the production username before deploying, or set it in Experience Builder > Settings > Guest User.
- [ ] **Default Workflow User:** Setup > Process Automation Settings > Default Workflow User = LSBC Automation (done in LSBC-Partial, 2 Dec 2026).
- [ ] **reCAPTCHA keys:** LSBC or OTS create Google reCAPTCHA v2 ("I'm not a robot" checkbox) keys on a state Google account for the production portal domain. Enter them in Setup > Custom Metadata Types > ReCaptcha Setting > Default (Site Key, Secret Key). Until they are entered, File a Complaint refuses every complaint and Sign Up refuses every sign-up (both paths).
- [ ] **No-reply sender:** verify `noreply@lsbc.louisiana.gov` as an organization-wide email address, and set the custom label `NoReplyEmailAddress` to it. The sandbox uses `noreply-sandbox@lsbc.louisiana.gov`.
- [ ] **Letterhead:** check the labels `LetterheadMailingAddress`, `LetterheadPhone` and `LetterheadWebsite` against LSBC's current letterhead (sandbox values: 11622 Sunbelt Court, Baton Rouge, Louisiana 70809; 225-756-3404; lsbc.louisiana.gov; no fax).
- [ ] **Account history tracking:** tick Home Parish, Certification Number and Maiden Name in Account > Set History Tracking (person fields can't be tracked through metadata).
- [ ] **Find a School demo data:** delete the mock staff (the person accounts named "… (Demo)": Jordan Sample, Casey Example, Riley Placeholder, Morgan Mockup, Taylor Sample, Avery Example, Quinn Testcase, and their Instructor relationships to Ray J's College of Hair., Aveda Arts & Sciences Institute Baton Rouge and LaSalle Tech - Baton Rouge) and clear the fake Public Email and Website on those three schools (`example.com`, `example.org`, `example.net`). Set Setup > Custom Metadata Types > Portal Setting > Default > Show School Staff on Find a School to off unless the Board has approved naming staff publicly (it is on in LSBC-Partial for the demo; the record in the repo deploys it ticked).

## When Shield encryption is switched on (15 Jan 2027)

Three fields are encrypted with probabilistic encryption (design `SEC-04`): `Contact.SocialSecurityNumber__c`, `Contact.DateOfBirth__c` and `PersonDisability.AccommodationDetails__c`. Nothing filters, sorts or builds a formula field on them, but every flow that reads or writes them must be run once after encryption is on, in LSBC-Partial and again in production. Tick each one after it is run through its real screen.

- [ ] **Encrypt the fields** (Setup > Encryption Policy > Encrypt Fields), then encrypt the values already stored (Setup > Encryption Statistics > Sync for Contact and Person Disability).
- [ ] **Student Enrollment, new student, as a school's portal user.** This is the one path where a portal user writes the social security number: a School Administrator adding a new student types the full number, and the flow (system context, without sharing) saves it with the date of birth on the new person account. Check that the account saves, the number reads back on the person to a user with Identity Access, and the school's portal user still can't see it anywhere afterwards. Also add a returning student: the flow finds them by first and last name and compares the date of birth after the query, so it must still find them.
- [ ] **Applicant details on any portal form** (`Subflow: Applicant Details`): shows ***-**-1234 and the year of birth only.
- [ ] **Completion and Initial License** (staff, `Screen Flow: Individual Application New Licensure`): shows the masked number.
- [ ] **Sign Up, new to the Board, as a guest:** saves the date of birth; a second sign-up with the same name and date of birth is told one is already waiting.
- [ ] **Review Portal Sign-Up** (staff): shows the date of birth and anyone on file with the same name.
- [ ] **Threading Permit:** the age check still works (the flow reads the date of birth and passes an age).
- [ ] **Decide** on an individual and a business application: issues a licence that expires on the birthday and a certification number ending in the birth month and day.
- [ ] **Accommodation request** on a portal form (`Subflow: Accommodation Request`): saves the details; only Reciprocity Desk, Testing Desk and Program Manager can read them.
- [ ] **CLOSE load scripts:** a test load into an encrypted sandbox still loads dates of birth (the loader matches on legacy keys, never on these fields).

## Portal sign-up approval

- [ ] **Assign Review Portal Sign-Up** to the Front Desk, Front Desk Supervisor and Program Manager users (it comes with their desk groups) and show them the list view New-to-Board Sign-ups Awaiting Approval on Home. New-to-Board applicants get no login until one of them approves.
- [ ] **Turnaround wording** (`OPEN-61`): replace "usually within two business days" on the Sign Up screens if LSBC gives another promise.

## School communications

- [ ] **Tell schools before the school portal opens** that students must be registered (Student Enrollment) before any hours are reported. From 2 Dec 2026 the platform refuses an hours entry for a student without a student registration (OPEN-24, BR-11b).

## Not decided on 2 Dec 2026 (don't act)

- The 13,212 unpaid CLOSE charges ($487,682) wait for the Board meeting: no write-offs and no due dates.
- Whether checks and money orders continue after cutover.
- The production migration volume (a scope and contract question): no production load work.
