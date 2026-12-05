export interface SkillOption {
  skill_id: string;
  name: string;
  category: string;
}

export const SKILL_CATALOG: SkillOption[] = [
  { skill_id: "python", name: "Python Programming", category: "Languages" },
  { skill_id: "pandas-numpy", name: "Pandas & NumPy", category: "Data" },
  { skill_id: "stats", name: "Probability & Statistics", category: "Data" },
  { skill_id: "ml-fundamentals", name: "Machine Learning Fundamentals", category: "AI / ML" },
  { skill_id: "deep-learning", name: "Deep Learning & PyTorch", category: "AI / ML" },
  { skill_id: "nlp-llm", name: "NLP & LLM Engineering", category: "AI / ML" },
  { skill_id: "mlops", name: "MLOps & Model Deployment", category: "AI / ML" },
  { skill_id: "sql", name: "SQL & Relational Databases", category: "Data" },
  { skill_id: "data-viz", name: "Data Visualization", category: "Data" },
  { skill_id: "ab-testing", name: "Experimentation & A/B Testing", category: "Data" },
  { skill_id: "excel-bi", name: "Spreadsheets & BI Dashboards", category: "Data" },
  { skill_id: "git", name: "Git & Version Control", category: "Core" },
  { skill_id: "html-css", name: "HTML5 & Modern CSS", category: "Frontend" },
  { skill_id: "javascript", name: "JavaScript (ES6+)", category: "Languages" },
  { skill_id: "typescript", name: "TypeScript", category: "Languages" },
  { skill_id: "react", name: "React & Component Architecture", category: "Frontend" },
  { skill_id: "rest-apis", name: "REST APIs & Auth", category: "Backend" },
  { skill_id: "postgresql", name: "PostgreSQL & Schema Design", category: "Data" },
  { skill_id: "docker", name: "Docker & Containers", category: "DevOps" },
  { skill_id: "nodejs", name: "Node.js & Express", category: "Backend" },
  { skill_id: "system-design", name: "System Design & Caching", category: "Architecture" },
  { skill_id: "accessibility", name: "Web Accessibility & Performance", category: "Frontend" },
  { skill_id: "linux", name: "Linux & Shell Scripting", category: "Core" },
  { skill_id: "networking", name: "Networking & DNS/HTTP", category: "Core" },
  { skill_id: "ci-cd", name: "CI/CD Pipelines", category: "DevOps" },
  { skill_id: "aws-cloud", name: "AWS Cloud & IAM", category: "DevOps" },
  { skill_id: "kubernetes", name: "Kubernetes & Orchestration", category: "DevOps" },
  { skill_id: "terraform", name: "Terraform & IaC", category: "DevOps" },
  { skill_id: "security-fundamentals", name: "AppSec & OWASP Top 10", category: "Security" },
  { skill_id: "threat-modeling", name: "Threat Modeling & Incident Response", category: "Security" },
];

const SKILL_NAME_MAP = new Map(SKILL_CATALOG.map((s) => [s.skill_id, s.name]));

export function skillName(skillId: string): string {
  return SKILL_NAME_MAP.get(skillId) ?? skillId;
}

export const INTEREST_OPTIONS: string[] = [
  "AI",
  "ML",
  "Python",
  "Data",
  "Analytics",
  "Web",
  "Fullstack",
  "Frontend",
  "Backend",
  "APIs",
  "Databases",
  "Cloud",
  "DevOps",
  "Systems",
  "Security",
  "UI",
];

export const GOAL_ROLE_OPTIONS: { id: string; label: string }[] = [
  { id: "ai-ml-engineer", label: "AI / ML Engineer" },
  { id: "data-scientist", label: "Data Scientist" },
  { id: "data-analyst", label: "Data Analyst" },
  { id: "fullstack-dev", label: "Full-Stack Developer" },
  { id: "backend-dev", label: "Backend Developer" },
  { id: "frontend-dev", label: "Frontend Developer" },
  { id: "devops-cloud", label: "DevOps / Cloud Engineer" },
  { id: "cybersecurity-analyst", label: "Cybersecurity Analyst" },
];

export const EDUCATION_OPTIONS: string[] = [
  "B.Tech / B.E.",
  "B.Sc / BCA",
  "M.Tech / MCA",
  "M.Sc",
  "Self-taught / Bootcamp",
  "Working Professional",
];

export const LEVEL_LABELS: Record<number, string> = {
  0: "0 - NONE",
  1: "1 - BASIC",
  2: "2 - WORKING",
  3: "3 - STRONG",
};
