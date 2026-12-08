"""What data the API accepts (Pydantic). One file per area, named after the view that uses it; shared field types and
cleaning rules are in fields.py, and the allowed values themselves in core/constants.

    fields.py       Email, Password, PersonName, LinkToken, LocalDateTime, Format, Goal, LeadSource... and the
                    email / phone / LinkedIn-link cleaning rules
    signin.py       LoginIn, PasswordChangeIn, PasswordResetRequestIn, PasswordResetIn, DeleteAccountIn
    signup.py       PersonalDetails, RegisterIn (sign-up page 1), SignupIn (by invitation), TokenIn (email confirmation)
    companies.py    CompanyIn (sign-up page 2 / "Add company"), CompanyUpdateIn, DeleteCompanyIn
    team.py         InviteIn
    accounts.py     AccountIn (adding a LinkedIn page), AccountEditIn (changing one)
    linkedin.py     ChoosePageIn, SyncIn (connecting a page to LinkedIn)
    docs.py         PageChecklist, Competitors (a page's shared documents) and KINDS
    posts.py        PostIn, SnapshotIn, PostAudienceIn (also the CSV import's rows)
    planner.py      PlannedPostIn, PlannedDetails, MarkPostedIn (also the Excel plan import's rows)
    leads.py        LeadIn
    knowledge.py    KnowledgeIn
    analytics.py    SimilarIn
    decisions.py    DecisionIn, VerdictIn
    ai.py           GenerateIn, TrendsIn, PostAssistIn, PostChatIn, ComparePostsIn
"""
