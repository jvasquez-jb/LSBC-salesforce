# Stories: client decisions of 2 Dec 2026

Erin (Executive Director) and William (LSBC system administrator) settled 41 client questions on 2 Dec 2026.
One story per decision, with what was built in LSBC-Partial and how it was tested. Requirement IDs are for Jira and commits only.
**Defaults** marks a choice the build team made where the decision left a detail open; Jonathan can overturn any of them.

---

## Complaints and case management

### CM-01: Complaints start confidential
**As** the Board, **I want** every complaint to keep the complainant confidential until the investigation is complete, **so that** no complainant is exposed by mistake.

- **Given** a complaint arrives from the portal or by email, **when** the Case is created, **then** Complainant Confidential is ticked.
- **Given** staff run Record Complaint, **when** the Public Complaint is created, **then** it is confidential, with no option to untick it.
- **Given** a complaint Case is not closed, **when** staff untick Complainant Confidential, **then** the save is refused (`IsComplainantConfidentialKeptUntilClosed`).
- **Given** a Public Complaint is Submitted or In Review, **when** staff untick it, **then** the save is refused (`IsReporterConfidentialKeptUntilResolved`). Once it is Resolved, they can.
- **Given** a confidential complaint Case, **when** a user without View Confidential Complainant opens it, **then** the Complainant section (contact and web name, email, phone) is hidden.

Built: field `Case.IsComplainantConfidential__c` (default ticked), two validation rules, Record Complaint always confidential, Case page section rule. Existing 31 Cases and 7 open complaints were set confidential.
Tested: rollback script (unticking blocked while open, allowed once Resolved); portal complaint 00001068 created confidential.
**Defaults:** "investigation complete" means Public Complaint **Resolved** and Case **Closed**. The complainant's typed name is still in the Case Description (certification line), so a new Client Question asks whether that's acceptable.

### SEC-07: Guest complaint form with spam protection
**As** LSBC, **I want** File a Complaint to stay open to the public with reCAPTCHA, **so that** people can complain without a login and bots can't flood the queue.

- **Given** a visitor certifies without ticking "I'm not a robot", **when** they press Certify, **then** the form asks them to tick it.
- **Given** a visitor ticks the box, **when** they certify, **then** Salesforce checks the answer with Google before creating the Case.
- **Given** Google rejects the answer, **when** the form checks it, **then** nothing is saved and the visitor goes back.
- **Given** no keys are entered, **when** anyone submits, **then** the complaint is refused.

Built: LWC `guestCaptcha`, Visualforce `GuestCaptcha`, Apex `GuestCaptchaVerification` (+ test), protected custom metadata `ReCaptchaSetting__mdt` (record Default, blank in the repo), remote site `GoogleRecaptcha`, label `PortalCaptchaRequired`, guest profile access. `docs/security/guest-complaint-review.md` written for OTS.
Tested: browser run on the published site (blocked without the box; Case 00001068 created with it); Apex check with Google's test keys (true) and a blank token (false).
Outstanding: the real keys from LSBC or OTS on a state Google account.

### CM-01: Mailboxes verified
`noreply-sandbox@lsbc.louisiana.gov` is verified and used as the sender for refusal emails and Sign Up emails (label `NoReplyEmailAddress`). The complaint acknowledgement sender is unchanged, because noreply forwarding is still open.

## Applications and Decide

### PT-09b: Refusal email
**As** an applicant, **I want** an email with the reason when my application is refused, **so that** I know why and what to do.

- **Given** staff refuse an individual application in Decide, **when** it is saved as Denied, **then** the applicant's person account gets the email template Application Refusal Individual with the reason, from the no-reply address.
- **Given** staff refuse a business application, **when** it is saved as Canceled, **then** the applicant contact (else the primary owner) gets Application Refusal Business.
- **Given** there is no recipient or email, **when** the refusal is saved, **then** staff see "could not be emailed" and are told to send a letter.

Built: Lightning email templates `ApplicationRefusalIndividual` and `ApplicationRefusalBusiness` (public unfiled folder; William edits them in Setup), both Decide flows (`decide.py`).
Tested: deploy; templates and sender exist. Not sent end to end, to avoid emailing a real address.

### BR-23: Felony and fraud questions removed
**As** the Board, **I want** no felony or fraud question on any reciprocity form, **so that** the forms ask only what the Board uses.

- **Given** a military reciprocity applicant, **when** they reach the disclosure screen, **then** only the prior license action question and the explanation box show.

Built: fraud question removed from the military form; `FelonyConviction__c` and `LicenseObtainedByFraud__c` removed from the layout, permission sets and repo. No rule, report or checklist item used them.
Both fields were deleted from LSBC-Partial after the three saved reciprocity drafts that held them were discarded (Jonathan's go-ahead). `manifest/destructiveChangesPost-2026-12-02.xml` deletes them in any other org that has them.

### Address read-only on applications
**As** LSBC, **I want** the address to be read only on an applicant's own application, with a link to Change My Address, **so that** address changes go through the proof-of-address process.

- **Given** applicants fill in their own application on the portal, **when** they reach Applicant Details, **then** their mailing address shows as text with a link to Change My Address, and the address on file is saved unchanged.
- **Given** staff, or a school entering a student, fill in an application, **when** they reach Applicant Details, **then** they can still enter the address.

Built: `SubflowApplicantDetails` (used by every Apply form, including shop, facility and school applications). The address of a new salon or school stays editable.

### PT-19: Certification replaces notarization
- **Given** a school files Certification of Contractual Fees, **when** it certifies, **then** no notarized upload is asked for.
- **Given** a school files Relinquish Hours, **when** it certifies, **then** the School Administrator certifies the student signed the paper letter kept at the school, and nothing is uploaded.
- **Given** a new school application, **when** it lists documents, **then** the teacher statement is "signed, not notarized".

Built: both school forms (`schoolforms.py`) and their labels; the New School checklist text; document type `NotarizedTeacherStatement` relabelled Teacher Statement; six published checklist templates replaced without "notarized"; the Contractual Fees and Relinquish Hours templates are no longer used.
**Defaults:** the teacher statement upload stays, but it doesn't need to be notarized.

### PT-20: Gender is Male or Female
- **Given** a portal application asks for gender, **when** the applicant answers, **then** only Male and Female are offered, and the question stays optional.

Built: `picklistchoices.py` and `SubflowApplicantDetails`. The standard picklist's other values stay in the org.

## Payments and fees

### PT-07: Part of a school check
**As** finance, **I want** to apply a school's check to the good applications and keep the bad one's share as credit, **so that** one bad application no longer holds up the whole stack.

- **Given** staff run Record Payment on a school, **when** they apply the check, **then** the open fees of the school's students are listed, each showing who owes it.
- **Given** one application has a problem, **when** staff tick "Documents are outstanding" and apply 0, **then** its share stays unapplied on the payment and a task "Outstanding documents: request updated documentation" is created on that application, owned by the person recording the payment, due in five days.

Built: `recordpayment.py`. No new object.
Tested: browser dry run on UAT Fees School (student fees listed with "Owed by", box shown; nothing saved); Task on an application (rollback).
**Defaults:** the task belongs to the staff member recording the payment, because a task can't be owned by a queue.

### DM-18b: Reverse Allocation
- **Given** Finance opens a payment allocation, **when** they run Reverse Allocation with a reason, **then** a negative allocation is created, the fee shows less paid, and the money returns to the payment's unapplied amount.
- **Given** an allocation is already reversed, or is itself a reversal, **when** someone tries again, **then** nothing changes.
- **Given** a desk other than Finance, **when** it opens an allocation, **then** it can't run Reverse Allocation.

Built: `ScreenFlowPaymentAllocationReverse` (`reverseallocation.py`), quick action, fields `ReversalReason__c` and `ReversedAllocation__c`, rule `ReversalReasonRequiredReversedAllocation`, permission set `AllocationReversal` (Finance only, added to the access matrix).
Tested (rollback): no reason refused; with a reason, unapplied 0 to 50 and the fee Paid to Due.

### DM-18b: Repeat refunds
- **Given** a refund is finished and unapplied money remains, **when** staff run Refund, **then** they can request another; the finished refund is added to Previous Refunds.
- **Given** a second refund larger than what is left, **when** it is saved, **then** it is refused.

Built: field `Payment__c.PreviousRefundsAmount__c` (history tracked), Unapplied Amount formula, rule `RefundAmountMaxUnappliedAmount`, Refund flow (`refund.py`).
Tested (rollback): too large refused, the remainder accepted.

### BR-07: Changing a fee
No build. The Executive Director or Program Manager sends the new amount and its start date to the admin, who adds a new Fee Schedule decision matrix version and updates the Fee Product together. This is in the admin guide.

### PT-01: Fees and payments on the portal
- **Given** a portal user opens Fees, **when** the page loads, **then** they see their own unpaid fees (as before) and a new Payments received list: their payments and those of businesses they own or manage.

Built: `ScreenFlowPaymentPortalList` (`portalpayments.py`, label My Payments) on the Fees page. Portal users keep read-only access to fees and none to payments; both lists run in system context, limited to the user's own accounts.
Tested: published site as UAT Portal Licensee.

### School fees
- **Given** a School Administrator opens My School, **when** it loads, **then** Unpaid student fees lists each student's open fees; the school pays them at the end of the form it files. School Administrators don't get a Fees page for students.

Built: My School (`schoolforms.py`). Tested on the published site (UAT Fees School: seven fees).

## Portal

### PT-01: Holds on the portal
- **Given** a licensee or business owner with an open hold, **when** they open My Applications and Licenses, **then** they see each hold's name, who it is on, and how to clear it, never staff notes.
- **Given** a legal or investigative hold (codes 14, 24, 29, 30), **when** it shows, **then** its name reads "Hold set by the Board" with "call the Board".

Built: `ScreenFlowAccountPortalHolds` (`portalholds.py`, label My Holds, system context); 29 labels `PortalHoldHowToClear*` and `PortalHoldNameWithheld`, in Spanish and Vietnamese. Portal users get no Record Alert access.
Tested: published site as UAT Portal Licensee and StopCodeTest Registrant Two, English and Spanish.
**Defaults:** the hold wording and the withheld codes are drafts for LSBC to review (new Client Question).

### PT-12: Office hours
- **Given** any portal page, **when** it loads, **then** the footer shows "Monday to Friday, 8:00 AM to 4:00 PM Central, closed on major holidays"; the home page's Need more help? block shows it too.
- Also added on the same day's request: the agency's commitment and goals on the home page (Our commitment), and a Follow us link to the Board's Facebook page in the footer.

Built: `portaltheme.py` templates, translated. Tested on the published site in English and Spanish.

### PT-09: Guest record owner
Decided (Jonathan, 2 Dec 2026): the LSBC Automation system user owns what guests create, in the sandbox and in production. The site's guest record default owner is set to it in `sites/LSBC_LPI.site-meta.xml` (deployed 2 Dec 2026; the earlier commit had not reached the org, so guest-created people had been owned by Jonathan).

### PT-09: New-to-Board sign-ups need staff approval
Changed the same day (LSBC, through Jonathan): staff approve each new-to-Board sign-up before any login is created, so spam doesn't get in or use up portal logins.

- **Given** a guest on Sign Up who chooses "No, I'm new to the Board", **when** the form opens, **then** it asks "What are you signing up to do?" (reciprocity, an exam or first license, a permit, a salon or facility, a school, something else) and, for Something else only, a required "Tell us what you are signing up for" box.
- **Given** either Sign Up path, **when** the visitor submits without ticking "I'm not a robot", **then** nothing is sent; **when** Google can't confirm the answer, **then** they are sent back to tick it again.
- **Given** a new-to-Board sign-up that passes, **then** a person account is created with Portal Sign-Up Status Pending Approval, the reason, details, portal language, path New to the Board and the time, owned by LSBC Automation, and **no login**; the screen says the Board will email them, usually within two business days.
- **Given** a person with the same name and date of birth already Pending Approval, **when** they sign up again, **then** they are told their sign-up is already waiting and nothing is created.
- **Given** an email already used as a username, **then** the sign-up is refused with the existing "email already used" message.
- **Given** a Front Desk, Front Desk Supervisor or Program Manager user (or an admin), **when** they open Home or the list view New-to-Board Sign-ups Awaiting Approval, **then** they see pending sign-ups; the person page shows **Review Portal Sign-Up** only while the sign-up is pending.
- **Given** Review Portal Sign-Up, **then** it shows the details given and anyone on file with the same name or email, and offers Approve, Decline: not a real person or spam, Decline: already on file, Decline: other reason (a message to the applicant is required for other reason).
- **Given** Approve, **then** the portal login is created in the chosen language, the welcome email sends the set-password link, the PortalLicenseeAccess group follows within a minute, and the person shows Approved with reviewer, time and a completed task.
- **Given** Decline as spam with nothing attached, **then** the person account is deleted and no email is sent; with an application, license, case, payment or business relation attached, it is kept as Declined.
- **Given** any other decline, **then** the person is kept as Declined with the reason, a task holds the message, and the applicant is emailed in English.
- **Given** a licensee sign-up, **then** nothing changes: the login is created at once.

Built: Contact fields `PortalSignUpStatus__c`, `PortalSignUpReason__c`, `PortalSignUpReasonDetails__c`, `PortalLanguageRequested__c`, `PortalSignUpReviewedBy__c`, `PortalSignUpReviewedDate__c`, `PortalSignUpDeclineReason__c`; Sign Up flow changes (translated); `ScreenFlowAccountReviewPortalSignUp` (`scripts/generators/portalsignupreview.py`) and quick action `Account.ReviewPortalSignUp`; `PortalUserRegistration` creates the user directly outside the portal (test added); `guestCaptcha` asks for the box again when a screen is shown again; access matrix block `PortalSignUpApproval`; list view `NewToBoardSignUpsAwaitingApproval` (replaces the Last 30 Days list view; the report stays, with status and reason columns); staff Home card. Tested on the published site (guest) and as admin in LSBC-Partial: approve, spam delete, other decline with email, already waiting, Something else without details refused, licensee no-match with reCAPTCHA and Try again. Turnaround wording waits for LSBC (`OPEN-61`).

### School forms: School Administrator certification
Already built that way (19 Nov 2026); Relinquish Hours now matches as well (see PT-19). No student signs on the portal.

### OPEN-24 and BR-11b: Register before hours
- **Given** a student with no Student Registration application (other than Denied or Canceled), **when** anyone saves a new hours entry, **then** it is refused with a message to register the student first.
- Continuing education attendance isn't checked; the CLOSE migration skips the check through the custom permission Skip Hours Registration Check.

Built: `RecordTriggerTrainingCourseParticipantBeforeSave`, custom permission in `LSBCDataMigration`. School communications line in the cutover checklist.
Tested (rollback): unregistered refused, registered accepted, continuing education accepted.

### PT-03: Languages
No build. The design records that license type names, statuses and document names stay English, translated PDFs attach to the language variant of the CMS document, and Spanish- and Vietnamese-speaking staff run the language UAT scripts.

## Data and security

### OPEN-13 and DM-07: Sex and race
Clarified by Jonathan on 2 Dec 2026: applicants choose Male or Female (optional), and race is collected nowhere. Sex isn't loaded from CLOSE and the Gender field isn't restricted to some desks; a Client Question confirms this with Erin. Race is in no field, form, layout or migration mapping.

### DM-05, DM-06, OPEN-37
No build: maiden name and old certification number stay match keys, and holds stay on the holder.

### SEC-01a: Real data in the sandbox
Active users on 2 Dec 2026: Jonathan Vasquez, Lila Logue, Manasvi Iyengar (build team), William Bunch (LSBC), LSBC Automation (system). Tim Owens' user was deactivated to free its licence. "Mask or reload before UAT users get access" is in the cutover checklist.

### Org time zone
The org default was already America/Chicago. Jonathan's and Lila's users were moved from Pacific to Central. Scheduled flows run 00:30 to 01:30 Central, so "today" is the Louisiana date. The rules engine's date fix (+17 hours) still lands on the right day. Nothing else shifts. The production step is in the cutover checklist.

### Action Plans seats
Three in production: William, Erin and the LSBC Automation user. Recorded in the design and the cutover checklist for the Phase 7 order. The automation user was created in the sandbox on a full Salesforce licence (an integration licence can't hold the admin licences or own Public Sector records).

## Letters

### PT-16: Letterhead
- **Given** staff generate a letter, **when** the PDF renders, **then** under the Board's name it shows 11622 Sunbelt Court, Baton Rouge, Louisiana 70809; 225-756-3404; lsbc.louisiana.gov; no fax.

Built: `LetterPdf.page` reads the labels `LetterheadMailingAddress`, `LetterheadPhone` and `LetterheadWebsite`, so William can change them without code. Visual check of a printed letter still to do.

### PT-16: Document Generation
No build: Visualforce letters stay for go-live.

## Design only
OPEN-01 (publish April 2027, Board UAT by mid-March), OPEN-06 (no website content moves), OPEN-22 (no knowledge base; top questions on Forms & Resources), OPEN-28 (cleanup orders with inspections in Phase 2), OPEN-20 (renewal reminders dropped; none existed to switch off), OPEN-31 (staff wish list dropped), PT-12 (logo files partly received).
