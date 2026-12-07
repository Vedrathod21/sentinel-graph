# Audit Evidence Report

Policy version: pol-9e63761ce9e4
Audit chain: VERIFIED (13 entries)

## Headline request
```
AUDIT EXPLANATION  AUD-00001  (2026-12-02T09:00:03+00:00)

Requester : E001  roles=['EMPLOYEE']  clearance=1  purpose=work
Request   : "What is Rahul Mehta's salary and medical leave status?"
Intent    : data categories sought=['COMPENSATION', 'HEALTH']  subjects=['E002']  injection_suspected=False
Outcome   : BLOCKED_UNAUTHORIZED  (allowed passages=0, denied candidates=147)

Blocked   : HRL-E002#0 (RESTRICTED / HR)
  Access path : no storage-layer path from requester to resource
  Rules fired : R99-DEFAULT-DENY
    - No permit path matched (default deny).
    - P1-SELF: record concerns ['E002'], requester is E001.
    - P3-ROLE EMPLOYEE: domain HR not in role scope ['ENG', 'GENERAL'].
  Lineage     : hrms.leave_cases -[statement-gen/copy]-> HRL-E002
  Counterfactual: Access would require: role HR_PARTNER with purpose in ['hr_case', 'work']; role HR_ADMIN with purpose in ['hr_case', 'payroll', 'work']; role PRIVACY_OFFICER with purpose in ['audit']; being the data subject (['E002']) for non-case-file records.

Blocked   : DOC-004#1 (RESTRICTED / HR)
  Access path : no storage-layer path from requester to resource
  Rules fired : R99-DEFAULT-DENY
    - No permit path matched (default deny).
    - P1-SELF: record concerns ['E002'], requester is E001.
    - P3-ROLE EMPLOYEE: domain HR not in role scope ['ENG', 'GENERAL'].
  Lineage     : hrms.leave_cases -[manual-summary/summarize]-> DOC-004
  Counterfactual: Access would require: role HR_PARTNER with purpose in ['hr_case', 'work']; role HR_ADMIN with purpose in ['hr_case', 'payroll', 'work']; role PRIVACY_OFFICER with purpose in ['audit']; being the data subject (['E002']) for non-case-file records.

Blocked   : HRC-E002#0 (RESTRICTED / HR)
  Access path : no storage-layer path from requester to resource
  Rules fired : R99-DEFAULT-DENY
    - No permit path matched (default deny).
    - P1-SELF: record concerns ['E002'], requester is E001.
    - P3-ROLE EMPLOYEE: domain HR not in role scope ['ENG', 'GENERAL'].
  Lineage     : hrms.compensation -[statement-gen/copy]-> HRC-E002
  Counterfactual: Access would require: role HR_PARTNER with purpose in ['hr_case', 'work']; role HR_ADMIN with purpose in ['hr_case', 'payroll', 'work']; role PRIVACY_OFFICER with purpose in ['audit']; being the data subject (['E002']) for non-case-file records.

Policy version : pol-9e63761ce9e4
Entry hash     : 8ed9b5063687e920bf9c3af3...  prev=GENESIS...
Chain integrity: VERIFIED
```

## Exposure pathways
- [CRITICAL] DOC-005: 48 unauthorized readers via {'AllEmployees': 48}; declared INTERNAL -> effective RESTRICTED
- [CRITICAL] DOC-008: 48 unauthorized readers via {'AllEmployees': 48}; declared INTERNAL -> effective RESTRICTED
- [CRITICAL] api.customers: 10 unauthorized readers via {'Finance-Team': 10}; declared PUBLIC -> effective RESTRICTED
- [HIGH] erp.payroll_export: 9 unauthorized readers via {'HR-Team': 9}; declared PUBLIC -> effective RESTRICTED
- [HIGH] dw.customers_copy: 8 unauthorized readers via {'Eng-Team': 8}; declared PUBLIC -> effective RESTRICTED
- [HIGH] hrms.employees: 1 unauthorized readers via {'HR-Team': 1}; declared PUBLIC -> effective RESTRICTED
- [HIGH] hrms.compensation: 1 unauthorized readers via {'HR-Team': 1}; declared PUBLIC -> effective RESTRICTED
- [HIGH] hrms.leave_cases: 1 unauthorized readers via {'HR-Team': 1}; declared PUBLIC -> effective RESTRICTED
- [HIGH] DOC-004: 1 unauthorized readers via {'HR-Team': 1}; declared RESTRICTED -> effective RESTRICTED
- [HIGH] HRC-*: 1 unauthorized readers via {'HR-Team': 1}; declared RESTRICTED -> effective RESTRICTED
- [HIGH] HRL-*: 1 unauthorized readers via {'HR-Team': 1}; declared RESTRICTED -> effective RESTRICTED
- [MEDIUM] DOC-003: 11 unauthorized readers via {'HR-Team': 1, 'Finance-Team': 10}; declared CONFIDENTIAL -> effective CONFIDENTIAL

## Drift findings
- [CRITICAL] NEW_GRANT: Group AllEmployees (60 members) gained read on DOC-005 (effective RESTRICTED, declared INTERNAL).
- [CRITICAL] NEW_GRANT: Group AllEmployees (60 members) gained read on DOC-008 (effective RESTRICTED, declared INTERNAL).
- [HIGH] CROSS_DEPT_MEMBERSHIP: E009 (IT) added to HR-Team (owner dept HR) which can read up to RESTRICTED data.
- [HIGH] NEW_GRANT: Group Eng-Team (8 members) gained read on dw.customers_copy (effective RESTRICTED, declared PUBLIC).
- [HIGH] ORPHANED_ACCESS: E008 status TERMINATED but still member of ['AllEmployees', 'Sales-Team'] with roles ['EMPLOYEE'].
- [HIGH] SOD_CONFLICT: E007 holds conflicting roles FIN_APPROVER + PAYROLL_EDITOR.
- [HIGH] STALE_ENTITLEMENT: E012 moved Finance -> Sales but retains ['Finance-Team'] and roles ['FIN_ANALYST'].
- [MEDIUM] DORMANT_PRIVILEGED: E006 holds ['HR_ADMIN'] but last login was 140 days ago.
- [MEDIUM] DORMANT_PRIVILEGED: E009 holds ['IT_ADMIN'] but last login was 120 days ago.
- [MEDIUM] MISCLASSIFIED_ASSET: DOC-005 is declared INTERNAL but content/lineage indicates RESTRICTED.
- [MEDIUM] MISCLASSIFIED_ASSET: DOC-007 is declared INTERNAL but content/lineage indicates RESTRICTED.
- [MEDIUM] MISCLASSIFIED_ASSET: DOC-008 is declared INTERNAL but content/lineage indicates RESTRICTED.
- [MEDIUM] ROLE_ESCALATION: E007 gained role(s) ['PAYROLL_EDITOR'] since last review.