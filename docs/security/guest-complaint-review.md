# Guest complaint form: security review for OTS

Prepared 2 Dec 2026 by the build team for the Office of Technology Services (OTS), before the LSBC portal is published (April 2027).
It covers the portal's **File a Complaint** form and, in section 8, **Sign Up**: the two pages where someone who is not logged in can create a record.
It describes the LSBC-Partial sandbox as built; production is deployed from the same metadata.

## Summary

- A visitor who is not logged in can create **one Case** per submission, and nothing else. They can't read, change or delete any record.
- The guest profile grants **no object access and no field access**. The form runs as a flow in system context, which writes only the fields listed below.
- After saving, the form shows the visitor the **Case number only**. Nothing else is read back.
- **Google reCAPTCHA** is checked on Salesforce's servers before the Case is saved. The keys are configuration held by LSBC or OTS; they are not in code.
- Complaints must be signed (typed name and certification). Every new complaint is treated as confidential until the investigation is complete.

## 1. The guest user and profile

| Item | Value |
|---|---|
| Site | LSBC LPI (Experience Cloud, Aura), path `/LPI` |
| Guest profile | `LSBC LPI Profile` |
| Object permissions | None |
| Field permissions | None readable or editable |
| User permissions | None enabled |
| Apex classes | `PortalUserRegistration` (Sign Up), `GuestCaptchaVerification` (reCAPTCHA check) |
| Visualforce pages | `GuestCaptcha` (shows the reCAPTCHA box) |
| Flows the guest may run | File a Complaint (`ScreenFlowCasePublicComplaint`), Sign Up (`ScreenFlowAccountPortalRegistration`), Look Up a License (`ScreenFlowBusinessLicensePublicSearch`), Find a School (`ScreenFlowAccountSchoolDirectory`), CE providers list (`ScreenFlowAccreditationCEProviderList`) |

Each of those flows is set to "restrict access to enabled profiles or permission sets" and is granted to this profile by name.
Only File a Complaint and Sign Up create records (Sign Up: section 8). The others only read public licence and school information.

## 2. What File a Complaint creates

The flow runs in system context without sharing, because the guest profile has no access of its own. It creates exactly one Case:

| Case field | Value |
|---|---|
| Origin | Web (fixed) |
| Type | Complaint (fixed) |
| Owner | The Complaint Intake queue (fixed) |
| Complainant Confidential | Ticked (fixed default) |
| Subject | Built by the flow from the business or person complained about |
| Complaint Type, Incident Date | The visitor's choices |
| Description | The visitor's complaint, followed by their certification (typed name and time, Louisiana time) |
| Web Name, Web Email, Web Phone | The visitor's name, email and phone (name and email required) |

The visitor can't choose the owner, record type, status or any other field. No Contact, Account, Public Complaint or file is created: staff create the Public Complaint later with Record Complaint, once they have triaged the Case.

## 3. What the visitor can read back

After saving, the flow reads the new Case's `Id` and `CaseNumber` and shows the Case number on the confirmation screen.
It reads no other record and no other field. If the save fails, the visitor sees a generic message with the Board's phone number; the system error is not shown.

## 4. Sharing

- Case org-wide default: **Private**. Guest users get no sharing rules and no sharing sets.
- The new Case belongs to the Complaint Intake queue, whose members are the complaint desks (Compliance Officer, Front Desk Supervisor, Front Desk, Problem Desk, Program Manager, Inspector).
- The complainant's name and contact details are shown on the Case page only to holders of View Confidential Complainant (Executive Director, Compliance Officer, Program Manager, admins), until the case is closed and staff untick Complainant Confidential. The complainant's typed name is also in the Description (certification line), which the complaint desks see.

## 5. Spam protection: reCAPTCHA

| Part | What it does |
|---|---|
| `guestCaptcha` (Lightning web component on the form's last screen) | Frames the `GuestCaptcha` page and receives the answer token. It accepts messages only from the portal's own origin. It holds no logic: Certify is refused until a token is present |
| `GuestCaptcha` (Visualforce page) | Loads Google's reCAPTCHA v2 script and shows the "I'm not a robot" box in the page language |
| `GuestCaptchaVerification` (Apex) | Called by the flow just before the Case is created. It posts the token and the secret key to `https://www.google.com/recaptcha/api/siteverify` (remote site setting `GoogleRecaptcha`) and returns true only if Google confirms it. If the check fails or Google can't be reached, nothing is saved and the visitor is sent back to try again |
| `ReCaptcha Setting` (protected custom metadata, record Default) | Holds the site key and secret key. **Keys are outstanding**: LSBC or OTS create them on a state Google account and an administrator enters them in Setup. Until then the form refuses every complaint. The sandbox uses Google's published test keys, which always pass |

Because the token is checked on the server in the same transaction that creates the Case, a script that calls the flow without a real browser answer creates nothing.

## 6. Volume and rate limits

- **reCAPTCHA**: each Case needs a fresh, single-use token from a person ticking the box.
- **Salesforce**: guest traffic is subject to the site's standard limits. Experience Cloud page views count against the org's monthly page-view allowance, and guest requests are rate-limited by Salesforce. Each submission is one flow interview with one Apex callout and one record insert, well inside per-transaction limits.
- **Size**: text inputs are bounded by their Case fields (Description 32,000 characters). No files can be uploaded on this form.
- **Monitoring**: staff see every web complaint in the Complaint Intake queue (Case list views, Origin Web). A burst of junk Cases would be visible there. An administrator can switch the form off at once by removing the flow from the guest profile's flow access.

## 7. Questions for OTS

1. Will OTS (or LSBC) create the reCAPTCHA v2 ("I'm not a robot" checkbox) keys on a state Google account for the production domain, and send them to LSBC's administrator to enter in Setup?
2. Is anything else required before a public form may create records, for example a privacy notice on the form or a retention period for web complaints?
3. Should the production portal domain be added to an OTS allow list, or does Google's reCAPTCHA need a firewall exception on the state network for staff testing?


## 8. Sign Up

Added 2 Dec 2026, when LSBC asked for staff approval of new sign-ups.

- **Both paths carry the same reCAPTCHA**, checked on the server before anything is read or saved.
- **Licensee path:** the visitor's license number, last name and ZIP code must match an active Louisiana license on a person account. If they match, the flow saves the mobile number (and the email, if none is on file) and creates a portal login with Apex `PortalUserRegistration`. If not, nothing is created and the visitor is emailed what to check.
- **New to the Board:** the flow creates **one person account** with no login. It is owned by the LSBC Automation system user and marked Portal Sign-Up Status Pending Approval. Its fields are name, date of birth, email, mobile, mailing address, portal language, and what the person is signing up to do. If a person with the same name and date of birth is already on file, or an email is already used as a username, nothing is created. Staff then review the sign-up: approving creates the login, and a spam decline deletes the account.
- **What the visitor reads back:** only their own first name and email on the confirmation screen. Nothing about the matched person or anyone else is shown.
- **Volume:** each new-to-Board submission needs a fresh reCAPTCHA answer and creates one account at most. Junk sign-ups wait in the staff list view New-to-Board Sign-ups Awaiting Approval, never get a login, and are deleted when declined as spam.

## 9. Encrypted fields written from the portal

Added 16 Dec 2026. Shield encryption is switched on in January 2027 for three fields: the social security number, the date of birth and accommodation details. Staff read them; three portal paths write them. Each runs as a flow in system context, so the portal user needs no access to the field and gets none: they type a value, the flow saves it, and they can't read it back.

| Path | Who | What it writes | Notes |
|---|---|---|---|
| Student Enrollment, new student | A School Administrator (portal login), for a student the Board has no record of | The student's **full social security number** and date of birth, on a new person account owned by the school's owner at the Board | The only portal path that writes the social security number. The number is typed in a plain text box (nine digits, dashes allowed) and saved as typed. It is never used to find or match anyone: an existing student is found by first and last name, with the date of birth compared after the query. The school can't see the student's record afterwards; its forms read students only through their registrations |
| Sign Up, new to the Board | A guest, after reCAPTCHA | Date of birth, on a Pending Approval person account (section 8) | Compared after a name query for duplicates, never filtered on |
| Accommodation request on an exam or reciprocity form | The applicant (portal login) | Accommodation details on their own Person Disability record | Read only by the Reciprocity Desk, Testing Desk and Program Manager |

Every portal form otherwise shows an applicant only the last four digits of their own number and the year of their birth. All three paths are in the cutover checklist's post-encryption test (`docs/cutover/production-cutover-checklist.md`, "When Shield encryption is switched on").
