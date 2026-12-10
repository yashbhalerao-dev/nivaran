# Reference data (synthetic)

District-level Maharashtra scenario with illustrative Nanded-district geography. All records are **synthetic**. They are
not official government records and are not descriptions of real incidents, departments, deadlines, contacts or
jurisdiction rules. Do not contact the placeholder email addresses or webhook IDs; they are intentionally non-operational.

| File | Rows | Used for |
| --- | --- | --- |
| `grievance_category_master.csv` | 30 | The **source of truth for policy**: sensitivity, identity hiding, whether the AI may complete the routine step, deadline (SLA), responsible department |
| `department_directory.csv` | 20 | Departments, default assignees, mock webhook ids |
| `mock_grievance_history.csv` | 800 | Retrieval (RAG) corpus and the resolution-time history behind deadline prediction |

Rules to keep when replacing this data with real, approved data:

* Sensitive categories are `auto_resolution_allowed=false`; sensitive cases are never closed by the AI.
* Read the Sensitive and Identity-Hiding flags at run time; never hard-code category policy.
* Retrieved historical cases are supporting evidence, not the decision.

Load with `python manage.py load_seed_data`. To use your own data, keep the same columns and run the command again.
