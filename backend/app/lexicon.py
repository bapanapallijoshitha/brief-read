from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from .schemas import Category, FieldName, ReasonCode


@dataclass(frozen=True)
class FieldMetadata:
    field: FieldName
    category: Category
    label: str
    weight: int  # Total across core fields = 100
    priority: str  # high | medium | low
    missing_question: str
    missing_reason: str
    brief_label: str
    checklist_to_confirm: str


@dataclass(frozen=True)
class PatternRule:
    rule_id: str
    pattern: str
    field: FieldName
    category: Category
    summary: str
    deliverable_tag: Optional[str] = None


@dataclass(frozen=True)
class VagueRule:
    rule_id: str
    pattern: str
    field: FieldName
    category: Category
    note: str
    question_tpl: str
    reason_code: ReasonCode = "vague_term"


@dataclass(frozen=True)
class RedFlagRule:
    rule_id: str
    pattern: str
    reason: str
    severity: str = "warning"
    field: FieldName = "features"
    question_tpl: str = ""


@dataclass(frozen=True)
class ContextRule:
    rule_id: str
    pattern: str
    summary: str


@dataclass(frozen=True)
class CorrectionRule:
    cue_id: str
    pattern: str


@dataclass(frozen=True)
class SpamRule:
    rule_id: str
    category: str
    pattern: str
    reason: str
    severity: str = "warning"


CORE_FIELDS_ORDER: List[FieldName] = [
    "project_type",
    "pages_or_scope",
    "features",
    "deadline",
    "content_owner",
    "budget",
    "visual_style",
    "revisions",
    "definition_of_done",
]

ALL_BRIEF_FIELDS_ORDER: List[FieldName] = [
    "about_client",
    "project_type",
    "pages_or_scope",
    "features",
    "visual_style",
    "platform_or_stack",
    "hosting_or_deployment",
    "integrations",
    "target_audience",
    "deadline",
    "budget",
    "content_owner",
    "revisions",
    "definition_of_done",
]

NUMBER_WORDS: Dict[str, int] = {
    "single": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}

_NUM_WORDS_ALT = "|".join(NUMBER_WORDS.keys())

FIELD_META: Dict[FieldName, FieldMetadata] = {
    "about_client": FieldMetadata(
        field="about_client",
        category="context",
        label="About the client",
        weight=0,
        priority="low",
        missing_question="",
        missing_reason="Background context only.",
        brief_label="About the client",
        checklist_to_confirm="client background context",
    ),
    "project_type": FieldMetadata(
        field="project_type",
        category="deliverable",
        label="Project type",
        weight=12,
        priority="high",
        missing_question="What type of deliverable do you need (for example website, web app, mobile app, design, or content)?",
        missing_reason="Project type was not specified.",
        brief_label="Project type",
        checklist_to_confirm="exact project type / format",
    ),
    "pages_or_scope": FieldMetadata(
        field="pages_or_scope",
        category="deliverable",
        label="Pages / deliverables",
        weight=15,
        priority="high",
        missing_question="How many pages, screens, or deliverables do you need, and what should each one cover?",
        missing_reason="Number or list of deliverables was not stated.",
        brief_label="Deliverables & scope",
        checklist_to_confirm="number and names of pages or deliverables",
    ),
    "features": FieldMetadata(
        field="features",
        category="feature",
        label="Features",
        weight=15,
        priority="high",
        missing_question="What must it be able to do (for example a contact form, user login, bookings, or payments)?",
        missing_reason="Required features or functionality were not specified.",
        brief_label="Features",
        checklist_to_confirm="required features and user actions",
    ),
    "deadline": FieldMetadata(
        field="deadline",
        category="date",
        label="Deadline / timeline",
        weight=15,
        priority="high",
        missing_question="What exact date do you need this live or delivered by, and what is behind that date?",
        missing_reason="No target deadline or launch date was given.",
        brief_label="Timeline",
        checklist_to_confirm="target launch or delivery date",
    ),
    "content_owner": FieldMetadata(
        field="content_owner",
        category="responsibility",
        label="Content owner",
        weight=12,
        priority="high",
        missing_question="Who will provide the text, images, and brand assets?",
        missing_reason="Responsibility for text, photos, or assets was not settled.",
        brief_label="Who supplies content",
        checklist_to_confirm="who supplies text, images, and assets",
    ),
    "budget": FieldMetadata(
        field="budget",
        category="budget",
        label="Budget",
        weight=10,
        priority="medium",
        missing_question="What is your target budget range for this project?",
        missing_reason="No budget or price range was stated.",
        brief_label="Budget",
        checklist_to_confirm="budget or price range",
    ),
    "visual_style": FieldMetadata(
        field="visual_style",
        category="constraint",
        label="Visual style",
        weight=8,
        priority="medium",
        missing_question="Can you share 1 or 2 reference examples or brand guidelines that show the visual style you want?",
        missing_reason="No style references or brand guidelines were given.",
        brief_label="Visual style",
        checklist_to_confirm="style references or brand guidelines",
    ),
    "revisions": FieldMetadata(
        field="revisions",
        category="constraint",
        label="Revisions",
        weight=6,
        priority="low",
        missing_question="How many rounds of revisions should be included before sign-off?",
        missing_reason="Number of revision rounds was not mentioned.",
        brief_label="Revision rounds",
        checklist_to_confirm="number of included revision rounds",
    ),
    "definition_of_done": FieldMetadata(
        field="definition_of_done",
        category="constraint",
        label="Definition of done",
        weight=7,
        priority="medium",
        missing_question="What counts as finished and ready for final sign-off (for example deployed on your domain, source files handed over)?",
        missing_reason="Acceptance criteria / definition of done was not defined.",
        brief_label="Definition of done",
        checklist_to_confirm="what counts as finished / handoff criteria",
    ),
    "platform_or_stack": FieldMetadata(
        field="platform_or_stack",
        category="constraint",
        label="Platform / tools",
        weight=0,
        priority="medium",
        missing_question="Do you have a preferred platform or tech stack (such as WordPress, Shopify, React, or Figma)?",
        missing_reason="Platform preference was not mentioned.",
        brief_label="Platform / stack",
        checklist_to_confirm="preferred platform or tech stack",
    ),
    "hosting_or_deployment": FieldMetadata(
        field="hosting_or_deployment",
        category="constraint",
        label="Hosting / handoff",
        weight=0,
        priority="low",
        missing_question="Where will this be hosted or published, and do you already have a domain/account?",
        missing_reason="Hosting or deployment target was not mentioned.",
        brief_label="Hosting / deployment",
        checklist_to_confirm="hosting and domain details",
    ),
    "target_audience": FieldMetadata(
        field="target_audience",
        category="constraint",
        label="Target audience",
        weight=0,
        priority="low",
        missing_question="Who is the primary audience or customer for this project?",
        missing_reason="Target audience was not described.",
        brief_label="Target audience",
        checklist_to_confirm="target audience or goal",
    ),
    "integrations": FieldMetadata(
        field="integrations",
        category="feature",
        label="Integrations",
        weight=0,
        priority="medium",
        missing_question="Does this need to connect to any third-party tools (CRM, email marketing, analytics, payment gateway)?",
        missing_reason="Third-party integrations were not specified.",
        brief_label="Integrations",
        checklist_to_confirm="third-party integrations",
    ),
}

# Business / client background context patterns (never become Confirmed requirements)
CONTEXT_PATTERNS: List[ContextRule] = [
    ContextRule(
        rule_id="CTX_BUSINESS_DESC",
        pattern=r"\b(?:i|we)\s+(?:run|own|manage|operate|started|founded)\s+(?:a|an|the)?\s*[^.,;\n]{2,50}",
        summary="Client business background",
    ),
    ContextRule(
        rule_id="CTX_BRANCH_COUNT",
        pattern=r"\b(?:we|i)\s+(?:currently\s+)?have\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:branches|locations|stores|shops|clinics|offices|staff|employees|doctors|team members)\b",
        summary="Client scale / locations",
    ),
    ContextRule(
        rule_id="CTX_LAUNCHING_BIZ",
        pattern=r"\bwe\s+are\s+(?:a\s+|launching\s+(?:a|an)\s+)[^.,;\n]{2,45}(?:clinic|bakery|law firm|restaurant|startup|agency|shop|studio)\b",
        summary="Client business context",
    ),
    ContextRule(
        rule_id="CTX_FOR_BIZ_AUDIENCE",
        pattern=r"\bfor\s+((?:local|our|my|a\s+local|the\s+local)\s+[a-z0-9][a-z0-9\s-]{2,35}?)(?=[.,;\n]|\s+(?:by|before|with|under|around|until|starting)\b|$)",
        summary="Target business / client domain",
    ),
]

_PAGE_NAME_ALT = (
    r"(?:home|landing|about|services?|pricing|contact|faq|blog|portfolio|"
    r"projects?|products?|gallery|testimonials?|team|checkout|cart|login|signup|register)"
)
_ASSET_WORDS = (
    r"(?:text|copy|content|photos?|photographs?|images?|logos?|assets?|media|"
    r"product docs?|brand assets?)"
)


CONFIRMED_PATTERNS: List[PatternRule] = [
    # Project types (multiple deliverables matched independently & tagged)
    PatternRule(
        rule_id="PT_ECOMMERCE",
        pattern=r"\b(?:e-?commerce\s+(?:[\w-]+\s+)?(?:website|site|store)|(?:shopify|woocommerce|online)\s+store|web ?shop)\b",
        field="project_type",
        category="deliverable",
        summary="Project type: e-commerce store",
        deliverable_tag="e-commerce store",
    ),
    PatternRule(
        rule_id="PT_LANDING_PAGE",
        pattern=r"\b(?:landing page|marketing page|sales page)\b",
        field="project_type",
        category="deliverable",
        summary="Project type: landing page",
        deliverable_tag="landing page",
    ),
    PatternRule(
        rule_id="PT_WEB_APP",
        pattern=r"\b(?:web ?app(?:lication)?|saas (?:app|platform|product)|dashboard app|react dashboard|web dashboard|customer portal|portal)\b",
        field="project_type",
        category="deliverable",
        summary="Project type: web application",
        deliverable_tag="web app",
    ),
    PatternRule(
        rule_id="PT_MOBILE_APP",
        pattern=r"\b(?:mobile app|ios app|android app|ios and android app|flutter app|react native app)\b",
        field="project_type",
        category="deliverable",
        summary="Project type: mobile app",
        deliverable_tag="mobile app",
    ),
    PatternRule(
        rule_id="PT_WEBSITE",
        pattern=r"\b(?:portfolio (?:site|website)|brochure (?:site|website)|wordpress (?:site|website)|webflow (?:site|website)|wix (?:site|website)|squarespace (?:site|website)|company website|business website|website|web ?site)\b",
        field="project_type",
        category="deliverable",
        summary="Project type: website",
        deliverable_tag="website",
    ),
    PatternRule(
        rule_id="PT_LOGO_DESIGN",
        pattern=r"\b(?:logo\s+design|brand\s+identity|brand\s+guidelines)\b|(?<!client-provided\s)(?<!provided\s)(?<!existing\s)(?<!our\s)(?<!own\s)\blogo\b",
        field="project_type",
        category="deliverable",
        summary="Project type: logo / brand design",
        deliverable_tag="logo / brand",
    ),
    PatternRule(
        rule_id="PT_UI_DESIGN",
        pattern=r"\b(?:ui/?ux design|wireframes?|prototype|figma design|pitch deck|brochure design)\b",
        field="project_type",
        category="deliverable",
        summary="Project type: UI/UX design",
        deliverable_tag="design",
    ),
    PatternRule(
        rule_id="PT_CONTENT",
        pattern=r"\b(?:blog posts?|articles?|copywriting|website copy|newsletter copy|case stud(?:y|ies)|product descriptions?)\b",
        field="project_type",
        category="deliverable",
        summary="Project type: content / copywriting",
        deliverable_tag="content",
    ),
    # Scope / quantities
    PatternRule(
        rule_id="SCOPE_SINGLE_PAGE",
        pattern=r"\b(?:single[- ]page|one[- ]page|1[- ]page)\b",
        field="pages_or_scope",
        category="deliverable",
        summary="Scope: single-page layout",
    ),
    PatternRule(
        rule_id="SCOPE_COUNT",
        pattern=rf"\b(?:\d+|{_NUM_WORDS_ALT})[\s-]+(?:pages?|screens?|views?|sections?|logos?|blog posts?|posts?|articles?|products?|emails?|banners?)\b",
        field="pages_or_scope",
        category="deliverable",
        summary="Explicit deliverable count stated",
    ),
    PatternRule(
        rule_id="SCOPE_NAMED_PAGES",
        pattern=rf"\b{_PAGE_NAME_ALT}(?:\s*,\s*{_PAGE_NAME_ALT})*(?:\s*,\s*and\s+{_PAGE_NAME_ALT}|\s+and\s+{_PAGE_NAME_ALT}|\s*,\s*{_PAGE_NAME_ALT})\b(?:\s+pages?\b)?",
        field="pages_or_scope",
        category="deliverable",
        summary="Named pages listed",
    ),
    PatternRule(
        rule_id="SCOPE_NAMED_PAGE_SINGLE",
        pattern=rf"\b{_PAGE_NAME_ALT}\s+pages?\b",
        field="pages_or_scope",
        category="deliverable",
        summary="Named page deliverable stated",
    ),
    # Features
    PatternRule(
        rule_id="FEAT_CONTACT_FORM",
        pattern=r"\b(?:contact form|lead form|inquiry form|signup form|quote form)\b",
        field="features",
        category="feature",
        summary="Feature: contact / inquiry form",
    ),
    PatternRule(
        rule_id="FEAT_BOOKING",
        pattern=r"\b(?:booking(?: system)?|appointment(?:\s+request)?(?:\s+form|\s+scheduling|s)?|calendar booking|reservations?)\b",
        field="features",
        category="feature",
        summary="Feature: booking / scheduling",
    ),
    PatternRule(
        rule_id="FEAT_CART",
        pattern=r"\b(?:shopping cart|cart)\b",
        field="features",
        category="feature",
        summary="Feature: shopping cart",
    ),
    PatternRule(
        rule_id="FEAT_PAYMENTS",
        pattern=r"\b(?:(?:online\s+)?payments?(?:\s+(?:options?|gateway|processing|integration))?|checkout|subscriptions?|billing|(?:pay(?:ments?|ing)?\s+(?:with|via|through|using)\s+(?:stripe|razorpay|paypal))|(?:(?:stripe|razorpay|paypal)\s+(?:payments?|checkout|billing|subscriptions?|integration)))\b",
        field="features",
        category="feature",
        summary="Feature: payments / checkout",
    ),
    PatternRule(
        rule_id="FEAT_MOBILE_SUPPORT",
        pattern=r"\b(?:mobile\s+support|mobile[- ]friendly|mobile\s+version|mobile\s+optimization|works?\s+(?:well\s+)?on\s+mobile|mobile\s+and\s+desktop(?:\s+support)?|desktop\s+and\s+mobile)\b",
        field="features",
        category="feature",
        summary="Feature: mobile support",
    ),
    PatternRule(
        rule_id="FEAT_ONLINE_ORDERING",
        pattern=r"\b(?:online ordering|food ordering|order(?:ing)? online)\b",
        field="features",
        category="feature",
        summary="Feature: online ordering",
    ),
    PatternRule(
        rule_id="FEAT_AUTH",
        pattern=r"\b(?:user\s+login(?:\s+system)?|user\s+accounts?|login(?:\s+system)?|sign[- ]?up|authentication|auth|member(?:ship)? portal|role[- ]based access)\b",
        field="features",
        category="feature",
        summary="Feature: user accounts / authentication",
    ),
    PatternRule(
        rule_id="FEAT_CMS_ADMIN",
        pattern=r"\b(?:admin (?:panel|dashboard)|cms|content management|dashboard|edit(?:ing)? content ourselves)\b",
        field="features",
        category="feature",
        summary="Feature: admin dashboard / CMS",
    ),
    PatternRule(
        rule_id="FEAT_BLOG",
        pattern=r"\b(?:blog|news section)\b",
        field="features",
        category="feature",
        summary="Feature: blog",
    ),
    PatternRule(
        rule_id="FEAT_SEARCH",
        pattern=r"\b(?:search(?: bar)?|filtering|filters|sorting)\b",
        field="features",
        category="feature",
        summary="Feature: search and filtering",
    ),
    PatternRule(
        rule_id="FEAT_NOTIFICATIONS",
        pattern=r"\b(?:email notifications?|push notifications?|notifications?|automated emails?|sms alerts?)\b",
        field="features",
        category="feature",
        summary="Feature: notifications",
    ),
    PatternRule(
        rule_id="FEAT_NEWSLETTER",
        pattern=r"\b(?:newsletter(?: signup)?)\b",
        field="features",
        category="feature",
        summary="Feature: newsletter",
    ),
    PatternRule(
        rule_id="FEAT_GALLERY",
        pattern=r"\b(?:photo gallery|image gallery|gallery)\b",
        field="features",
        category="feature",
        summary="Feature: gallery",
    ),
    PatternRule(
        rule_id="FEAT_MAPS",
        pattern=r"\b(?:google maps?|interactive map|maps? integration|store locator)\b",
        field="features",
        category="feature",
        summary="Feature: maps",
    ),
    PatternRule(
        rule_id="FEAT_MULTILINGUAL",
        pattern=r"\b(?:multi[- ]?lingual|multi[- ]language|english and \w+|two languages)\b",
        field="features",
        category="feature",
        summary="Feature: multi-language support",
    ),
    PatternRule(
        rule_id="FEAT_DARK_MODE",
        pattern=r"\b(?:dark mode|light and dark mode)\b",
        field="features",
        category="feature",
        summary="Feature: dark mode support",
    ),
    PatternRule(
        rule_id="FEAT_CHAT",
        pattern=r"\b(?:live chat|chatbot|ai chat|whatsapp chat|chat)\b",
        field="features",
        category="feature",
        summary="Feature: chat",
    ),
    PatternRule(
        rule_id="FEAT_REVIEWS",
        pattern=r"\b(?:reviews?|testimonials?|ratings?)\b",
        field="features",
        category="feature",
        summary="Feature: reviews / testimonials",
    ),
    PatternRule(
        rule_id="FEAT_SEO",
        pattern=r"\b(?:seo(?: optimization)?|meta tags|sitemap)\b",
        field="features",
        category="feature",
        summary="Feature: SEO",
    ),
    PatternRule(
        rule_id="FEAT_ANALYTICS",
        pattern=r"\b(?:analytics|tracking|ga4)\b",
        field="features",
        category="feature",
        summary="Feature: analytics",
    ),
    PatternRule(
        rule_id="FEAT_API",
        pattern=r"\b(?:rest api|api endpoints?|api integration|webhooks?)\b",
        field="features",
        category="feature",
        summary="Feature: API",
    ),
    PatternRule(
        rule_id="FEAT_SECURITY_EXPLICIT",
        pattern=r"\b(?:https|ssl(?:\s+certificate)?|two[- ]factor(?:\s+auth(?:entication)?)?|2fa|mfa|oauth\s*2?(?:\.\d)?|sso|single\s+sign[- ]on|gdpr(?:\s+compliant)?|hipaa(?:\s+compliant)?|pci[- ]dss|data\s+encryption|end[- ]to[- ]end\s+encryption|audit\s+logs?)\b",
        field="features",
        category="feature",
        summary="Feature: security / compliance",
    ),
    PatternRule(
        rule_id="A11Y_EXPLICIT",
        pattern=r"\b(?:wcag(?:\s+\d+(?:\.\d+)?)?(?:\s+a{1,3})?|ada\s+complian(?:t|ce)|screen[- ]reader(?:\s+support)?|keyboard\s+navigation|aria[- ]labeled)\b",
        field="definition_of_done",
        category="constraint",
        summary="Accessibility standard stated",
    ),
    PatternRule(
        rule_id="PERF_METRIC",
        pattern=r"\b(?:(?:under|below|within|<)\s*\d+(?:\.\d+)?\s*(?:s|sec|secs|seconds?|ms)\b(?:\s+(?:load(?:\s+time)?|response(?:\s+time)?))?|\d[\d,]*\+?\s+concurrent\s+users?|99(?:\.\d+)?%\s+uptime)\b",
        field="definition_of_done",
        category="constraint",
        summary="Performance target stated",
    ),
    PatternRule(
        rule_id="FEAT_ECOMMERCE",
        pattern=r"\b(?:e-?commerce|product catalog)\b",
        field="features",
        category="feature",
        summary="Feature: e-commerce",
    ),
    # Platform / stack (recognizes iOS, Android, WordPress, Shopify, Webflow, "no code", etc.)
    PatternRule(
        rule_id="PLAT_TECH",
        pattern=r"\b(?:wordpress|webflow|shopify|wix|squarespace|react|next\.?js|vue|svelte|flutter|react native|fastapi|django|node\.?js|woocommerce|figma|canva|tailwind|ios|android|no[- ]code)\b",
        field="platform_or_stack",
        category="constraint",
        summary="Platform / stack specified",
    ),
    # Hosting / deployment
    PatternRule(
        rule_id="HOST_TARGET",
        pattern=r"\b(?:vercel|render|netlify|aws|firebase|hostinger|godaddy|cpanel|our own domain|existing domain|app store|play store|github repo(?:sitory)?|figma file)\b",
        field="hosting_or_deployment",
        category="constraint",
        summary="Hosting / handoff target stated",
    ),
    # Integrations
    PatternRule(
        rule_id="INT_THIRD_PARTY",
        pattern=r"\b(?:hubspot|salesforce|mailchimp|calendly|google\s+calendar|zoom|twilio|sendgrid|slack|intercom|zendesk|quickbooks|xero|zapier|airtable|notion|google\s+sheets|google\s+analytics|crm\s+integration|erp\s+integration|social\s+media\s+integration|third[- ]party\s+apis?)\b",
        field="integrations",
        category="feature",
        summary="Third-party integration named",
    ),
    # Concrete visual style
    PatternRule(
        rule_id="STYLE_CONCRETE",
        pattern=r"\b(?:brand\s+guidelines|style\s+guide|existing\s+(?:logo|brand\s+colors?|palette)|(?:using|follow(?:ing)?)\s+(?:our|the)\s+(?:figma|wireframes?|brand\s+kit)|color\s+palette\s*[:#]?\s*#[0-9a-fA-F]{3,6}|reference\s+(?:sites?|links?)\s*:\s*\S+|https?://\S+|(?:like|similar\s+to)\s+[a-z0-9-]+\.[a-z]{2,}(?:/\S*)?)\b",
        field="visual_style",
        category="constraint",
        summary="Concrete style reference or brand guide provided",
    ),
    # Explicit deadlines & dates
    PatternRule(
        rule_id="DATE_PREFIXED",
        pattern=r"\b(?:by|before|on|until|launch(?:ing)?(?: by)?|live by|due(?: on| by)?)\s+(?:tomorrow|\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+\d{4})?|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|(?:(?:this|next)\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|(?:this|next)\s+(?:week|month)|(?:the\s+)?end of (?:the\s+)?(?:week|month|q[1-4]))\b",
        field="deadline",
        category="date",
        summary="Target date stated",
    ),
    PatternRule(
        rule_id="DATE_DURATION",
        pattern=r"\b(?:(?:within|in|under|inside)\s+\d+[-\s]+(?:business\s+)?(?:days?|weeks?|months?)|(?<!from\s)\d+[-\s]+(?:business\s+)?(?:days?|weeks?|months?)\s+(?:deadline|timeline|turnaround|delivery|launch|window)|(?:deadline|timeline|turnaround|delivery)\s*(?:is|of|:|-)\s*(?:about|around)?\s*\d+[-\s]+(?:business\s+)?(?:days?|weeks?|months?)|(?:deadline|timeline|turnaround|delivery)\s+(?:changed\s+|updated\s+|moved\s+|shifted\s+)?(?:from\s+\d+(?:[-\s]+(?:business\s+)?(?:days?|weeks?|months?))?\s+)?to\s+\d+[-\s]+(?:business\s+)?(?:days?|weeks?|months?))\b",
        field="deadline",
        category="date",
        summary="Explicit timeline duration stated",
    ),
    PatternRule(
        rule_id="DATE_STANDALONE",
        pattern=r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+\d{4})?|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|next\s+week|the\s+end\s+of\s+the\s+month|end\s+of\s+month)\b",
        field="deadline",
        category="date",
        summary="Calendar date / timeframe stated",
    ),
    # Explicit budgets
    PatternRule(
        rule_id="BUDGET_CURRENCY",
        pattern=r"(?:[$€£₹]\s?\d+(?:,\d{3})*(?:\.\d{1,2})?(?:\s?[kKmM])?(?:\s*(?:[-–to]+|\band\b)\s*[$€£₹]?\s?\d+(?:,\d{3})*(?:\.\d{1,2})?(?:\s?[kKmM])?)?|\b(?:rs\.?|inr)\s*\d+(?:,\d{3})*(?:\.\d{1,2})?(?:\s?[kKmM])?\b|\b\d+(?:\.\d+)?\s*(?:thousand|lakh|lakhs|crore|velu)\s*(?:rupees|rupaye|rupaiye|rs\.?|inr|usd|dollars?)?\b|\b\d+(?:,\d{3})*(?:\s?[kK])\s*(?:usd|inr|eur|gbp|rs\.?|dollars?|rupees?)?\b|\b\d+(?:,\d{3})+(?:\s+(?:usd|inr|eur|gbp|rs\.?|dollars?|rupees|rupaye|rupaiye?))\b|\b\d+\s+(?:usd|inr|eur|gbp|rs\.?|dollars?|rupees|rupaye|rupaiye?)\b)",
        field="budget",
        category="budget",
        summary="Explicit budget amount stated",
    ),
    # Content owner
    PatternRule(
        rule_id="OWNER_CLIENT_SEND",
        pattern=rf"\b(?:(?:our\s+\w+\s+(?:team|manager|lead|staff|office|clinic|company|business)|the\s+(?:client|clinic|practice|company|business|team|shop|store|owner|founder|hospital|agency|studio)|we|i|client)(?:'ll|\s+will|\s+can|\s+are|\s+is)?\s+(?:going\s+to\s+)?(?:send|sending|provide|provides|providing|supply|supplies|supplying|share|shares|sharing|give|giving)\s+(?:all\s+|the\s+|our\s+|my\s+)?{_ASSET_WORDS}(?:\s*(?:,|and)\s*(?:all\s+|the\s+|our\s+|my\s+)?{_ASSET_WORDS})*|(?:client|customer)[- ](?:provided|supplied)\s+{_ASSET_WORDS}(?:\s*(?:,|and)\s*{_ASSET_WORDS})*|content\s+is\s+ready|{_ASSET_WORDS}(?:\s*(?:,|and)\s*{_ASSET_WORDS})*\s+(?:will\s+be|are|is)\s+(?:client[- ]provided|client[- ]supplied|(?:provided|supplied|sent|shared|given)\s+by\s+(?:me|us|our\s+team|the\s+client|the\s+clinic|the\s+owner|client))|(?:we|i)\s+have\s+(?:all\s+|the\s+|our\s+)?(?:photos?|photographs?|images?|text|copy|content|logos?|assets?)\s*(?:ready)?|you\s+(?:write|handle|create|provide|source)\s+(?:all\s+|the\s+)?(?:copy|text|content|images?|photos?|photographs?)|need you to write the (?:copy|text|content))\b",
        field="content_owner",
        category="responsibility",
        summary="Content ownership stated",
    ),
    # Revisions
    PatternRule(
        rule_id="REV_ROUNDS",
        pattern=rf"\b(?:\d+|{_NUM_WORDS_ALT})\s+rounds?\s+of\s+(?:revisions?|changes?|edits?|feedback)|\bup\s+to\s+\d+\s+(?:revision\s+rounds?|revisions?|rounds?)|\b(?:\d+|{_NUM_WORDS_ALT})\s+(?:revision\s+rounds?|revisions?)(?:\s+included)?\b|\b(?:\d+|{_NUM_WORDS_ALT})\s+rounds?\b",
        field="revisions",
        category="constraint",
        summary="Revision limit stated",
    ),
    # Definition of done
    PatternRule(
        rule_id="DOD_CRITERIA",
        pattern=r"\b(?:done when|counts? as finished|acceptance criteria|live on (?:our|the) domain|deployed to (?:our|vercel|render|netlify)|deliver(?:ed)? as (?:figma|zip|github|source code)|handed over with source code|source files?\s+(?:included|handed over|delivered)|mobile and desktop tested)\b",
        field="definition_of_done",
        category="constraint",
        summary="Definition of done / handoff criteria stated",
    ),
    # Target audience
    PatternRule(
        rule_id="AUDIENCE_STATED",
        pattern=r"\b(?:for\s+(?:our|local|small|b2b|b2c)\s+(?:customers|clients|patients|students|dental clinic|law firm|restaurant|bakery|saas founders|shoppers)|target audience\s*[:is]+\s*[^.,;\n]+)\b",
        field="target_audience",
        category="constraint",
        summary="Target audience / business context stated",
    ),
]

VAGUE_LEXICON: List[VagueRule] = [
    VagueRule(
        rule_id="VAGUE_MODERN",
        pattern=r"\bmodern\b",
        field="visual_style",
        category="constraint",
        note="Subjective visual term ('modern') with no concrete references.",
        question_tpl="Can you share 1 or 2 examples that show what \"{quote}\" means to you?",
    ),
    VagueRule(
        rule_id="VAGUE_CLEAN",
        pattern=r"\bclean\b",
        field="visual_style",
        category="constraint",
        note="Subjective style term ('clean') without layout or reference examples.",
        question_tpl="What does \"{quote}\" look like to you — can you share 1 or 2 reference links?",
    ),
    VagueRule(
        rule_id="VAGUE_SIMPLE",
        pattern=r"\bsimple\b",
        field="visual_style",
        category="constraint",
        note="Vague term ('simple') — could mean minimal visuals or minimal functionality.",
        question_tpl="When you say \"{quote}\", do you mean a minimal visual look, fewer pages, or limited features?",
    ),
    VagueRule(
        rule_id="VAGUE_MINIMAL",
        pattern=r"\bminimal(?:ist)?\b",
        field="visual_style",
        category="constraint",
        note="Subjective aesthetic term without brand colors, typography, or references.",
        question_tpl="Can you share 1 or 2 reference designs showing the \"{quote}\" style you have in mind?",
    ),
    VagueRule(
        rule_id="VAGUE_AESTHETIC",
        pattern=r"\bsleek\b|\bpolished\b|\bfresh\b|\beye[- ]catching\b|\bcool\b|(?<!would be )\bnice\b(?!\s+to\s+have)|\battractive\b|\bstunning\b|\bbeautiful\b|\bstylish\b|\btrendy\b|\belegant\b|\bappealing\b|\b(?:great|good)[- ]looking\b",
        field="visual_style",
        category="constraint",
        note="Subjective aesthetic adjective without concrete design criteria.",
        question_tpl="Could you share 1 or 2 examples that match the \"{quote}\" look you want?",
    ),
    VagueRule(
        rule_id="VAGUE_PROFESSIONAL",
        pattern=r"\bprofessional\b",
        field="visual_style",
        category="constraint",
        note="Subjective tone ('professional') — needs industry or brand references.",
        question_tpl="What kind of \"{quote}\" feel are you aiming for (for example corporate, editorial, or playful), and do you have brand guidelines?",
    ),
    VagueRule(
        rule_id="VAGUE_USABILITY",
        pattern=r"\buser[- ]friendly\b|\bintuitive\b|\beasy to use\b",
        field="features",
        category="feature",
        note="Usability goal without concrete user flows or feature requirements.",
        question_tpl="Which specific user flows need to be \"{quote}\", and what actions should visitors take?",
    ),
    VagueRule(
        rule_id="VAGUE_QUALITY_BENCHMARK",
        pattern=r"\bhigh[- ]converting\b|\bresponsive\b",
        field="definition_of_done",
        category="constraint",
        note="Quality requirement stated broadly without measurable acceptance criteria.",
        question_tpl="What specific criteria or benchmarks define \"{quote}\" for your launch?",
    ),
    VagueRule(
        rule_id="VAGUE_SECURITY",
        pattern=r"\b(?:bank[- ]grade\s+security|fully\s+secure|very\s+secure|secure|data\s+security)\b",
        field="features",
        category="feature",
        note="Security expectation stated broadly without concrete controls or compliance scope.",
        question_tpl="You mentioned \"{quote}\" — which specific security measures are required (such as HTTPS, role-based access, 2FA, or GDPR/compliance checks)?",
    ),
    VagueRule(
        rule_id="VAGUE_ACCESSIBILITY",
        pattern=r"\b(?:accessibility|a11y|fully\s+accessible|accessible)\b",
        field="definition_of_done",
        category="constraint",
        note="Accessibility expectation stated without a concrete WCAG level or testing scope.",
        question_tpl="You mentioned \"{quote}\" — should the build meet a specific standard like WCAG 2.1 AA with keyboard and screen-reader checks?",
    ),
    VagueRule(
        rule_id="VAGUE_PERFORMANCE",
        pattern=r"\b(?:(?:support|handle|scale\s+for)(?:s|ing)?\s+(?:many|lots\s+of|thousands\s+of|millions\s+of|hundreds\s+of|heavy|high|concurrent)\s+users?|many\s+concurrent\s+users?|high\s+(?:traffic|concurrency|load|scalability)|scalable|scalability|low\s+latency|(?:very|super|really|extremely|ultra)\s+fast|fast\s+(?:loading|load\s+times?|performance|speed|response(?:\s+times?)?)|loads?\s+(?:very\s+)?(?:fast|quickly)|(?:must|should|needs?\s+to)\s+be\s+(?:very\s+)?fast|high[- ]speed)\b",
        field="definition_of_done",
        category="constraint",
        note="Performance and scalability requirement stated without measurable metrics (not a delivery deadline).",
        question_tpl="Your brief mentions performance goals ({quote}) — how many peak concurrent users should the site support, and what target page-load or response time (in seconds) is required?",
    ),
    VagueRule(
        rule_id="VAGUE_URGENCY",
        pattern=r"\bquickly\b|\b(?:need\s+it\s+fast|build\s+(?:it|this)\s+fast|fast\s+(?:delivery|turnaround|launch)|done\s+fast|launched\s+fast)\b|\basap\b|\bas soon as possible\b|\burgent(?:ly)?\b|\bright away\b|\bimmediately\b|(?<!talk\s)(?<!speak\s)\bsoon\b|\bshortly\b|\brush\b",
        field="deadline",
        category="date",
        note="Vague urgency phrase with no specific calendar date.",
        question_tpl="You mentioned \"{quote}\" — what exact date do you need this live by, and what is driving that date?",
    ),
    VagueRule(
        rule_id="VAGUE_RELAXED_DATE",
        pattern=r"\bno rush\b|\bwhenever\b|\bflexible timeline\b|\bsometime (?:next|this) (?:week|month)\b",
        field="deadline",
        category="date",
        note="Open-ended timing with no target milestone or completion date.",
        question_tpl="Even with \"{quote}\", what target week or date would you ideally like to wrap up by?",
    ),
    VagueRule(
        rule_id="VAGUE_SCOPE_SIZE",
        pattern=r"\ba few pages\b|\bseveral pages\b|\bsome pages\b|\bfew screens\b|\bsmall website\b|\bbasic website\b|\bbasic site\b|\bbasic app\b",
        field="pages_or_scope",
        category="deliverable",
        note="Unbounded scope phrase without an exact page/screen count or list.",
        question_tpl="You mentioned \"{quote}\" — how many exact pages or screens do you need, and what is each one?",
    ),
    VagueRule(
        rule_id="VAGUE_ETC_LIST",
        pattern=r"\betc\.?\b|\band more\b|\bthings like that\b|\bstuff like that\b|\band so on\b",
        field="features",
        category="feature",
        note="Open-ended list ('etc.' / 'things like that') leaves additional features undefined.",
        question_tpl="You wrote \"{quote}\" — could you list every specific feature you expect in v1?",
    ),
    VagueRule(
        rule_id="VAGUE_REFERENCE_SITE",
        pattern=r"\b(?:something like|similar to)\s+[^.,;\n]{1,45}",
        field="features",
        category="feature",
        note="Reference comparison without specifying which features are actually needed.",
        question_tpl="Which exact parts of \"{quote}\" do you need in this first version, and what can be left out?",
        reason_code="reference_only",
    ),
    VagueRule(
        rule_id="VAGUE_REFERENCE_BARE",
        pattern=r"\b(?:something like|similar to)\b",
        field="features",
        category="feature",
        note="Reference comparison without specifying which features are actually needed.",
        question_tpl="Which exact parts of \"{quote}\" do you need in this first version, and what can be left out?",
        reason_code="reference_only",
    ),
    VagueRule(
        rule_id="VAGUE_BUDGET",
        pattern=r"\blow budget\b|\btight budget\b|\bcheap(?:ly)?\b|\baffordable\b|\breasonable (?:price|rate|budget)\b|\bbudget[- ]friendly\b|\bflexible budget\b|\bgood price\b|\bcheap rate\b|\bbudget\s+(?:is|seems|can\s+be)\s+(flexible|open|negotiable|tbd|unspecified|to\s+be\s+decided)\b|\bhaven't\s+finalized\s+(?:the\s+)?budget\b|\bnot\s+finalized\s+(?:the\s+)?budget\b",
        field="budget",
        category="budget",
        note="Non-numeric budget phrasing without an actual range.",
        question_tpl="Since you noted \"{quote}\", what numeric budget range are you working within?",
    ),
    VagueRule(
        rule_id="VAGUE_REVISIONS",
        pattern=r"\buntil (?:we are|we're|i am|i'm) happy\b|\ba few tweaks\b|\bsome changes\b|\bunlimited (?:revisions|tweaks|edits|changes)\b|\brevisions?\s*[:is-]+\s*unlimited\b|\bas many revisions as (?:needed|we want|required)\b",
        field="revisions",
        category="constraint",
        note="Open-ended revision expectation without a fixed round limit.",
        question_tpl="To avoid open-ended rounds beyond \"{quote}\", how many revision rounds should be included?",
    ),
    VagueRule(
        rule_id="VAGUE_CONTENT_PARTIAL",
        pattern=r"\bwe have some (?:text|content|photos|images)\b|\bmostly ready\b|\bhelp with content\b",
        field="content_owner",
        category="responsibility",
        note="Unclear how much content is finalized vs needs writing or sourcing.",
        question_tpl="For \"{quote}\", which exact copy and images will you supply vs what do you need us to create?",
    ),
    # Transliterated Hinglish / Telugu common terms
    VagueRule(
        rule_id="VAGUE_URGENCY_TRANSLIT",
        pattern=r"\b(?:jaldi|jald\s+se|thoda\s+jaldi|twaraga|ventane)\b",
        field="deadline",
        category="date",
        note="Urgency expression ('jaldi' / 'twaraga' / 'ventane') without an exact launch date.",
        question_tpl="You mentioned \"{quote}\" — what exact calendar date do you need this live by?",
        reason_code="vague_term",
    ),
    VagueRule(
        rule_id="VAGUE_SCOPE_TRANSLIT",
        pattern=r"\b(?:kitne|ketne|enni|inni)\s+(?:pages?|screens?|modules?)\b",
        field="pages_or_scope",
        category="deliverable",
        note="Open question or unfixed scope count in Hinglish/Telugu.",
        question_tpl="Regarding \"{quote}\" — how many exact pages or screens do you want included in v1?",
        reason_code="missing_value",
    ),
]

RED_FLAG_LEXICON: List[RedFlagRule] = [
    RedFlagRule(
        rule_id="RF_UNLIMITED_REVISIONS",
        pattern=r"\bunlimited (?:revisions|tweaks|edits|changes)\b|\brevisions?\s*[:is-]+\s*unlimited\b|\bas many revisions as (?:needed|we want|required)\b",
        reason="Open-ended revision commitment without a cap can cause unbounded rework.",
        severity="serious",
        field="revisions",
        question_tpl="You mentioned \"{quote}\" — to keep timelines predictable, how many revision rounds should we include?",
    ),
    RedFlagRule(
        rule_id="RF_UNPAID_EXPOSURE",
        pattern=r"\bunpaid(?:\s+test(?:\s+project)?)?\b|\bfree trial work\b|\bfor exposure\b|\bportfolio piece\b|\bno budget\b|\bpay(?:ed|id)? later\b|\bprofit share\b",
        reason="Unpaid, deferred, or non-monetary compensation risk — confirm paid terms upfront.",
        severity="serious",
        field="budget",
        question_tpl="You wrote \"{quote}\" — can you confirm the paid budget range and milestone schedule before we start?",
    ),
    RedFlagRule(
        rule_id="RF_MINIMIZING_EFFORT",
        pattern=r"\bshould be (?:easy|quick|simple)\b|\b(?:just a )?small change\b|\bjust a quick\b|\bonly take(?:s)? (?:an hour|a day|a couple hours)\b",
        reason="Client is estimating effort or minimizing scope before requirements are settled.",
        severity="warning",
        field="pages_or_scope",
        question_tpl="Since you noted \"{quote}\", let's lock in the exact deliverable list so there are no surprises.",
    ),
    RedFlagRule(
        rule_id="RF_DEFERRED_SPEC",
        pattern=r"\b(?:we(?:'ll| will) )?figure (?:it |the rest )?out(?:\s+later)?\b|\bwe(?:'ll| will) decide later\b|\bdetails later\b",
        reason="Key requirements deferred past project start — high scope-creep risk.",
        severity="serious",
        field="pages_or_scope",
        question_tpl="You mentioned \"{quote}\" — which core features must be decided now before quoting?",
    ),
    RedFlagRule(
        rule_id="RF_GIGANTIC_COMP",
        pattern=r"\blike (?:amazon|uber|airbnb|instagram|netflix|tiktok)\b",
        reason="Enterprise-scale product comparison without a scoped MVP feature list.",
        severity="warning",
        field="features",
        question_tpl="You compared this to \"{quote}\" — which specific parts should v1 match?",
    ),
    RedFlagRule(
        rule_id="RF_UNCONTROLLED_OUTCOME",
        pattern=r"\bmake it viral\b|\bguarantee(?:d)? (?:sales|traffic|rank #1)\b",
        reason="Outcome expectation outside normal engineering/design control.",
        severity="warning",
        field="definition_of_done",
        question_tpl="You mentioned \"{quote}\" — what concrete technical deliverables count as finished for sign-off?",
    ),
]

UNCERTAINTY_CUES_RE = re.compile(
    r"\b(?:not\s+(?:yet\s+)?(?:sure|certain|decided)\s+(?:whether|if|about)|unsure\s+(?:whether|if|about)|not\s+sure\s+if|don't\s+know\s+(?:whether|if|yet)|haven't\s+decided\s+(?:whether|if|yet|on)|undecided\s+(?:whether|if|on|about)|still\s+(?:deciding|unsure|figuring\s+out)\s*(?:whether|if|about|on)?|yet\s+to\s+decide|may\s+or\s+may\s+not)\b",
    re.IGNORECASE,
)

NON_EXCLUSION_NEG_RE = re.compile(
    r"\b(?:no\s+(?:later|more|less|fewer)\s+than|not\s+(?:more|later|less|fewer|exceeding)\s+than|not\s+(?:only|just)|nothing\s+more\s+than)\b",
    re.IGNORECASE,
)

TRAILING_NEGATION_RE = re.compile(
    r"\b(?:is|are|was|were)?\s*(?:no\s+longer\s+(?:needed|required)|not\s+(?:needed|required)|isn't\s+(?:needed|required)|aren't\s+(?:needed|required)|can\s+be\s+(?:skipped|dropped|removed|excluded|left\s+out)|to\s+be\s+(?:skipped|dropped|removed|excluded|left\s+out))\b",
    re.IGNORECASE,
)

NEGATION_CUES_RE = re.compile(
    r"\b(?:no|not|without|don't\s+need|do\s+not\s+need|don't\s+want|do\s+not\s+want|skip|exclude|won't\s+need|will\s+not\s+need|never|neither|nahi|nhi|naa|vaddu|vaddhu|oddu|akkarledu|avasarledu)\b",
    re.IGNORECASE,
)

HEDGING_CUES_RE = re.compile(
    r"\b(?:maybe|perhaps|possibly|probably|might|may\s+(?:need|want|add|include|require)|could|if\s+possible|would\s+be\s+nice(?:\s+to\s+have)?|nice\s+to\s+have|ideally|optionally|optional|later|phase\s*2|shayad|ho\s+sake\s+toh|okavela)\b",
    re.IGNORECASE,
)

# Clause/sentence-initial self-correction cues (longest multi-word cues ordered first)
CORRECTION_CUES: List[CorrectionRule] = [
    CorrectionRule(cue_id="no wait", pattern=r"\bno[,\s]+wait\b"),
    CorrectionRule(cue_id="on second thought", pattern=r"\bon\s+second\s+thought\b"),
    CorrectionRule(cue_id="change of plan", pattern=r"\bchange\s+of\s+plan\b"),
    CorrectionRule(cue_id="scratch that", pattern=r"\bscratch\s+that\b"),
    CorrectionRule(cue_id="ignore that", pattern=r"\bignore\s+that\b"),
    CorrectionRule(cue_id="i mean", pattern=r"\bi\s+mean\b"),
    CorrectionRule(cue_id="correction", pattern=r"\bcorrection\b"),
    CorrectionRule(cue_id="actually", pattern=r"\bactually\b"),
    CorrectionRule(cue_id="instead", pattern=r"\binstead\b"),
    CorrectionRule(cue_id="rather", pattern=r"\brather\b"),
    CorrectionRule(cue_id="sorry", pattern=r"\bsorry\b"),
    CorrectionRule(cue_id="update:", pattern=r"\bupdate\s*:"),
    CorrectionRule(cue_id="edit:", pattern=r"\bedit\s*:"),
    CorrectionRule(cue_id="wait", pattern=r"\bwait\b"),
]

FEATURE_CONCEPT_GROUPS = [
    {"login", "authentication", "auth", "signup", "sign", "account", "accounts", "membership"},
    {"payment", "payments", "checkout", "stripe", "razorpay", "paypal", "billing", "cart", "subscription", "subscriptions"},
    {"booking", "bookings", "appointment", "appointments", "scheduling", "reservation", "reservations"},
    {"cms", "admin", "dashboard", "blog"},
    {"search", "filter", "filtering", "filters"},
    {"chat", "chatbot"},
]


def features_share_concept(text_a: str, text_b: str) -> bool:
    stop = {"no", "not", "without", "need", "want", "needed", "required", "now", "add", "with"}
    words_a = set(re.findall(r"[a-z]{3,}", text_a.lower())) - stop
    words_b = set(re.findall(r"[a-z]{3,}", text_b.lower())) - stop
    if words_a & words_b:
        return True
    for grp in FEATURE_CONCEPT_GROUPS:
        if (words_a & grp) and (words_b & grp):
            return True
    return False


def parse_currency_amount(text: str) -> Optional[float]:
    """Normalize currency expressions ('₹15k', 'Rs. 15,000', '1.5 lakh', '15 thousand rupees', '$400') to float."""
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*([kKmM])?", text)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    suffix = (m.group(2) or "").lower()
    if suffix == "k":
        val *= 1000.0
    elif suffix == "m":
        val *= 1_000_000.0
    low = text.lower()
    if "crore" in low:
        val *= 10_000_000.0
    elif "lakh" in low:
        val *= 100_000.0
    elif "thousand" in low:
        val *= 1000.0
    return val


SPAM_LEXICON: List[SpamRule] = [
    SpamRule(
        rule_id="SPAM_OVERPAYMENT_SCAM",
        category="payment_scam",
        pattern=r"\b(?:cashier'?s?\s+check|overpay(?:ment)?|send\s+(?:back\s+)?the\s+(?:difference|extra)|refundable\s+(?:security\s+)?(?:deposit|fee)\s+upfront|verification\s+fee|crypto(?:currency)?\s+wallet\s+verification|western\s+union|moneygram)\b",
        reason="Classic payment or advance-fee scam phrasing — never accept checks/overpayments or pay upfront verification fees.",
        severity="serious",
    ),
    SpamRule(
        rule_id="SPAM_PHISHING_ARCHIVE",
        category="phishing_link",
        pattern=r"(?:\b(?:download|open)\s+(?:this|the)\s+(?:\.?zip|\.?rar|\.?exe|specs?\s+archive|project\s+file)\b|\b(?:bit\.ly|tinyurl\.com|shorturl\.at|cutt\.ly)/\S+|\bpassword\s*[:=]\s*\S+)",
        reason="Suspicious archive password or shortened link bait often used to deliver malware or phishing pages.",
        severity="serious",
    ),
    SpamRule(
        rule_id="SPAM_OFF_PLATFORM_BAIT",
        category="off_platform_bait",
        pattern=r"(?:\b(?:contact|message|dm|reach|ping|text)\s+(?:my\s+(?:manager|assistant|director)|me|us)?\s*(?:directly\s+|only\s+)?on\s+(?:telegram|whatsapp|signal)\b|t\.me/[A-Za-z0-9_]+|\bkindly\s+revert\s+back\s+asap\b|\burgently\s+hiring\s+remote\b)",
        reason="Immediate push to off-platform messaging (Telegram/recruiter bait) before sharing genuine project requirements.",
        severity="warning",
    ),
    SpamRule(
        rule_id="SPAM_BULK_SEO_BLAST",
        category="bulk_seo_spam",
        pattern=r"\b(?:guest\s+post(?:ing)?\s+(?:service|opportunity)|buy\s+(?:real\s+)?(?:followers|likes|backlinks|traffic)|guaranteed\s+(?:#1|first\s+page|1st\s+page)\s+(?:google\s+)?ranking|casino\s+(?:promo|backlinks)|crypto\s+airdrop\s+promo|earn\s+\$\d[\d,]+\s+(?:weekly|daily))\b",
        reason="Automated bulk SEO, backlink, or promotional spam blast rather than a genuine project brief.",
        severity="warning",
    ),
]
