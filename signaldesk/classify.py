"""Rule-based job-title normalization: role family, seniority and hiring flags.

Every decision returns the rule that fired, so a rep or reviewer can see why a title was
classified the way it was. Rules are ordered: the first match wins within each dimension.
"""
import re

FAMILIES = ("people_ops", "finance", "frontline", "clinical_professional", "corporate", "not_a_role")
SENIORITIES = ("executive", "director", "manager", "individual")


def _rx(*words):
    return re.compile(r"\b(?:" + "|".join(words) + r")\b", re.I)


# --- role family -------------------------------------------------------------------------
NOT_A_ROLE = _rx(r"talent community", r"general application", r"future opportunities",
                 r"always hiring", r"right role", r"externship application", r"training program",
                 r"subcontractor")
# Product, engineering and design titles often contain "payroll", "benefits" or "HR"
# because of the product area, not the team: they must be checked before people/finance.
PRODUCT_AREA = _rx(r"product manager", r"engineer", r"engineering", r"designer", r"design manager",
                   r"product counsel", r"product marketing", r"data scien\w*", r"developer ecosystem")
HR_SYSTEMS = _rx(r"workday", r"hris", r"people tech", r"ukg", r"adp", r"paycor", r"bamboohr")
PEOPLE = _rx(r"hr", r"human resources", r"people", r"recruit\w*", r"talent acquisition",
             r"compensation", r"total rewards", r"l&d", r"learning and development",
             r"learning & development", r"hr business partner")
FINANCE = _rx(r"fp&a", r"financial planning", r"controller", r"accounting", r"accountant",
              r"cash application", r"cash ops", r"credit analyst", r"liquidity", r"treasury",
              r"controls", r"cfo", r"chief financial", r"accounts payable", r"accounts receivable")
CLINICAL_PRO = _rx(r"physician", r"veterinarian", r"veterinary (?:cardiologist|dermatologist|dentist|"
                   r"internist|neurologist|ophthalmologist|radiologist|surgeon|medical oncologist)",
                   r"criticalist", r"therapist", r"dietitian", r"social work\w*", r"lcsw",
                   r"bereavement")
CLINICAL_ASSIST = _rx(r"therapist assistant")
FRONTLINE = _rx(r"technician\w*", r"assistant", r"aide", r"attendant", r"rn", r"lvn", r"lvt", r"rvt",
                r"nurse", r"nursing", r"medical assistant", r"sales associate", r"store manager",
                r"assistant store manager", r"area manager", r"warehouse", r"fulfillment", r"driver",
                r"custodial", r"site supervisor", r"inventory supervisor", r"bar", r"bartender",
                r"host", r"hostess", r"line cook", r"cook", r"chef", r"sous chef", r"dishwasher",
                r"server", r"dining room", r"teacher", r"food service", r"esthetician",
                r"client experience representative", r"client (?:care|service)s? representative",
                r"client services supervisor", r"customer experience specialist", r"kitchen",
                r"intake", r"field service", r"veterinary coordinator", r"care manager",
                r"case manager", r"clinical team manager", r"home health", r"wellness supervisor",
                r"administrative assistant", r"patient care")
CORPORATE_OVERRIDE = _rx(r"product development", r"counsel", r"it internal controls", r"sales development", r"account executive",
                         r"executive assistant", r"quality and compliance", r"eligibility",
                         r"partnership advocate", r"campus ambassador", r"liaison")


def role_family(title):
    t = title.strip()
    if NOT_A_ROLE.search(t):
        return "not_a_role", "not-a-role phrase"
    if PRODUCT_AREA.search(t) and not HR_SYSTEMS.search(t):
        return "corporate", "product/engineering title (domain words ignored)"
    if HR_SYSTEMS.search(t):
        return "people_ops", "HR systems title"
    if CORPORATE_OVERRIDE.search(t):
        return "corporate", "corporate override phrase"
    if CLINICAL_ASSIST.search(t):
        return "frontline", "clinical assistant"
    if CLINICAL_PRO.search(t):
        return "clinical_professional", "licensed clinical professional"
    if FINANCE.search(t):
        return "finance", "finance keyword"
    if PEOPLE.search(t):
        return "people_ops", "people/HR keyword"
    if FRONTLINE.search(t):
        return "frontline", "frontline keyword"
    return "corporate", "default"


# --- seniority ---------------------------------------------------------------------------
EXEC = _rx(r"chief \w+", r"c[efot]o", r"vice president", r"vp", r"svp", r"evp", r"president")
# "Executive Assistant to the CEO" or "Director ... for US CEO" names who the role supports.
SUPPORTS_EXEC = re.compile(r"\b(?:to|for)\s+(?:the\s+)?(?:\w+\s+)?(?:ceo|cfo|coo|cto|president)\b", re.I)
HEAD_OF = re.compile(r"^\s*head of\b", re.I)
DIRECTOR = _rx(r"director")
IC_DIRECTOR = _rx(r"account director")
# "Manager" is usually a people manager, except in these IC title patterns.
IC_MANAGER = _rx(r"product manager", r"program manager", r"account manager", r"partner manager",
                 r"success manager", r"account growth manager", r"onboarding manager",
                 r"marketing manager", r"process manager", r"delivery manager", r"contracts manager",
                 r"advisory manager", r"compensation manager", r"sales manager", r"systems manager",
                 r"case manager", r"relationship manager", r"partnerships manager")
GROUP_MANAGER = _rx(r"group product manager", r"engineering manager", r"design manager",
                    r"data science manager")
MANAGER = _rx(r"manager", r"supervisor", r"sous chef", r"head chef", r"team lead")
MANAGER_PREFIX = re.compile(r"^\s*(?:senior\s+|sr\.?\s+)?manager\b", re.I)


def seniority(title):
    t = title.strip()
    exec_hit = EXEC.search(SUPPORTS_EXEC.sub("", t))
    if exec_hit or HEAD_OF.search(t):
        return "executive", "executive title"
    if DIRECTOR.search(t) and not IC_DIRECTOR.search(t):
        return "director", "director title"
    if GROUP_MANAGER.search(t):
        return "manager", "manager of a product, design or engineering team"
    if MANAGER_PREFIX.search(t):
        return "manager", "title starts with Manager"
    if MANAGER.search(t) and not IC_MANAGER.search(t):
        return "manager", "people-manager title"
    return "individual", "default"


PART_TIME = re.compile(r"part[\s-]?time|per diem|relief|casual|seasonal|weekend", re.I)
SHIFT = re.compile(r"overnight|swing|dayshift|after-hours|weekend|per diem", re.I)


def classify(title):
    fam, fam_rule = role_family(title)
    sen, sen_rule = seniority(title)
    return {
        "role_family": fam,
        "seniority": sen,
        "part_time": bool(PART_TIME.search(title)),
        "shift_language": bool(SHIFT.search(title)),
        "hr_systems": bool(HR_SYSTEMS.search(title)),
        "why": {"role_family": fam_rule, "seniority": sen_rule},
    }
