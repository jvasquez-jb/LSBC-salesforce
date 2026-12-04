"""The staff Home page of the LSBC Licensing app (flexipages/LSBCLicensingHomePage), one page for every desk.

Each card shows only to users holding its custom permission (Home<Card>). Who holds which is the Home Page tab of
docs/LSBC Access Matrix.xlsx, which security.py turns into one permission set per card in the desks' permission set
groups (administrators hold them all). A card also lists only the records its viewer can already see. Today's Tasks
and Today's Events show to everyone.

Salesforce assigns Home pages by app and profile, and every desk shares the LSBC Standard User profile, so desks
can't have separate pages: the visibility rules do the work instead.

Run from the repo root:  python3 -I scripts/generators/homepage.py
then deploy the custom permissions and Home permission sets (security.py) before the page.
"""
import re
import site
import sys
from xml.sax.saxutils import escape

sys.path.append(site.getusersitepackages())  # openpyxl lives in the user site; -I drops it
import openpyxl  # noqa: E402

OUT = 'force-app/main/default/flexipages/LSBCLicensingHomePage.flexipage-meta.xml'

# Card (custom permission) -> its components, in page order. ('list', object, list view) or ('dashboard', name).
# The main column (top) holds the work queues, then money, then the dashboard; the right-hand column (sidebar)
# holds open stop codes, then everyone's tasks and events.
MAIN = [
    ('HomeApplicationsAwaitingReview', [('list', 'IndividualApplication', 'ApplicationsAwaitingReview'),
                                        ('list', 'BusinessLicenseApplication', 'ApplicationsAwaitingReview')]),
    ('HomeRenewalsAwaitingReview', [('list', 'IndividualApplication', 'RenewalsAwaitingReview'),
                                    ('list', 'BusinessLicenseApplication', 'RenewalsAwaitingReview')]),
    ('HomeReciprocityApplicationsAwaitingReview', [('list', 'IndividualApplication', 'ReciprocityApplicationsAwaitingReview')]),
    ('HomeStudentRegistrationsAwaitingReview', [('list', 'IndividualApplication', 'StudentRegistrationsAwaitingReview')]),
    ('HomeExaminationsAwaitingReview', [('list', 'IndividualApplication', 'ExaminationsAwaitingReview')]),
    ('HomeSignUpsAwaitingApproval', [('list', 'Account', 'NewToBoardSignUpsAwaitingApproval')]),
    ('HomeDocumentsFlaggedForReview', [('list', 'DocumentChecklistItem', 'DocumentsFlaggedForReview')]),
    ('HomeLicensesReadyToPrint', [('list', 'BusinessLicense', 'LicensesReadyToPrint')]),
    ('HomeOpenComplaints', [('list', 'PublicComplaint', 'OpenComplaints')]),
    ('HomeGeneralInquiries', [('list', 'Case', 'OpenGeneralInquiries')]),
    ('HomePaymentsReceivedThisWeek', [('list', 'Payment__c', 'PaymentsReceivedThisWeek')]),
    ('HomeRefundsAwaitingVerification', [('list', 'Payment__c', 'RefundsAwaitingVerification')]),
    ('HomeFeesDue', [('list', 'RegulatoryTrxnFee', 'DueFees')]),
    ('HomeOperationsDashboard', [('dashboard', 'LSBCOperations')]),
]
SIDEBAR = [('HomeOpenStopCodes', [('list', 'RecordAlert', 'OpenStopCodes')])]
EVERYONE = [('runtime_sales_activities:todayTaskContainer', 'runtime_sales_activities_todayTaskContainer'),
            ('home:eventContainer', 'home_eventContainer')]
# Inline editing only where the desk's own queue is edited from the list (applications); not on accounts or money.
INLINE_EDIT = {'IndividualApplication', 'BusinessLicenseApplication'}

# Every card on the page must be on the Home Page tab, and the other way round.
wb = openpyxl.load_workbook('docs/LSBC Access Matrix.xlsx')
hp = wb['Home Page']
sheet = []
r = 5
while hp.cell(r, 2).value:
    sheet.append(hp.cell(r, 2).value)
    r += 1
cards = [c for c, _ in MAIN + SIDEBAR]
if set(sheet) != set(cards):
    sys.exit(f'Home Page tab and homepage.py differ: only in the tab {sorted(set(sheet) - set(cards))}, '
             f'only here {sorted(set(cards) - set(sheet))}')


def prop(name, value):
    return (f'                <componentInstanceProperties>\n                    <name>{name}</name>\n'
            f'                    <value>{value}</value>\n                </componentInstanceProperties>\n')


def rule(perm):
    return (f'                <visibilityRule>\n                    <criteria>\n'
            f'                        <leftValue>{{!$Permission.CustomPermission.{perm}}}</leftValue>\n'
            f'                        <operator>EQUAL</operator>\n                        <rightValue>true</rightValue>\n'
            f'                    </criteria>\n                </visibilityRule>\n')


def item(body):
    return f'        <itemInstances>\n            <componentInstance>\n{body}            </componentInstance>\n        </itemInstances>\n'


def component(perm, c):
    if c[0] == 'dashboard':
        props = prop('dashboardName', c[1]) + prop('height', '900') + prop('hideOnError', 'true')
        return item(props + '                <componentName>desktopDashboards:embeddedDashboard</componentName>\n'
                    f'                <identifier>{perm}{c[1]}</identifier>\n' + rule(perm))
    _, obj, view = c
    props = (prop('enableInlineEdit', 'true' if obj in INLINE_EDIT else 'false') + prop('entityName', obj)
             + prop('filterName', view) + prop('hideActionBar', 'false') + prop('hideSearchBar', 'false'))
    ident = re.sub(r'\W', '', f'{perm}{obj}')
    return item(props + '                <componentName>flexipage:filterListCard</componentName>\n'
                f'                <identifier>{ident}</identifier>\n' + rule(perm))


def region(name, body):
    return f'    <flexiPageRegions>\n{body}        <name>{name}</name>\n        <type>Region</type>\n    </flexiPageRegions>\n'


main = ''.join(component(p, c) for p, cs in MAIN for c in cs)
side = ''.join(component(p, c) for p, cs in SIDEBAR for c in cs)
side += ''.join(item(f'                <componentName>{n}</componentName>\n                <identifier>{i}</identifier>\n')
                for n, i in EVERYONE)
desc = ('Staff home in the LSBC Licensing app, one page for every desk: each card shows only to holders of its '
        'Home custom permission, given by desk on the Home Page tab of the access matrix. Tasks and events show to everyone.')
assert len(desc) <= 255
xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<FlexiPage xmlns="http://soap.sforce.com/2006/04/metadata">\n'
       f'    <description>{escape(desc)}</description>\n'
       + region('top', main) + region('bottomLeft', '') + region('bottomRight', '') + region('sidebar', side)
       + '    <masterLabel>LSBC Licensing Home</masterLabel>\n    <template>\n        <name>home:desktopTemplate</name>\n'
       '    </template>\n    <type>HomePage</type>\n</FlexiPage>\n')
open(OUT, 'w').write(xml)
print(f'{OUT}: {len(MAIN) + len(SIDEBAR)} cards')
