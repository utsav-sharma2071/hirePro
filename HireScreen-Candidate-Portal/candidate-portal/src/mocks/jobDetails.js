// Builds the full job description shown on Job Details (phase 1 mock).
// Items may contain **bold** markers; the screen renders them as emphasised text.

const REQ_IDS = { 'HS-2041': 'REQ-2026-0842', 'HS-2032': 'REQ-2026-0791', 'HS-2004': 'REQ-2026-0755' };
export const reqIdFor = (job) => REQ_IDS[job.id] || `REQ-2026-${job.id.slice(3)}`;

const GROUPS = {
  Engineering: 'HireScreen Platform Engineering Group • Cloud Enterprise Services',
  'Quality Assurance': 'HireScreen Quality Engineering Group • Cloud Enterprise Services',
  Data: 'HireScreen Data & AI Group • Cloud Enterprise Services',
  'Product & Analytics': 'HireScreen Product & Operations Group • Cloud Enterprise Services',
};

const JAVA_BACKEND = {
  department: 'Core Engineering',
  about:
    'We are seeking an experienced Java Developer to join our Platform Engineering team. In this role, you will be responsible for designing and developing scalable microservices that handle recruitment workflows, background verification processing, and candidate notifications. You will work closely with distributed architectural components, guaranteeing low-latency transactions and 99.99% service reliability.',
  responsibilities: [
    '**Design, build, and maintain** efficient, reusable, and reliable Java code within a high-throughput microservices ecosystem.',
    '**Integrate microservices** with RESTful APIs, relational databases (PostgreSQL), and asynchronous message queues (Apache Kafka).',
    '**Ensure high performance**, responsiveness, and minimal latency for high-volume verification transactions across corporate tenant databases.',
    '**Collaborate with cross-functional teams** including QA automation engineers, Product Managers, and Cloud Infrastructure specialists to deliver sprint commitments.',
  ],
  requiredSkills: [
    '3 to 6 years of hands-on software development experience with **Java 11 or higher** and the **Spring Boot framework**.',
    'Solid understanding of relational database design (PostgreSQL/MySQL), transaction isolation, indexing strategies, and writing complex queries.',
    'Demonstrated experience building, securing (OAuth2/JWT), and consuming enterprise-grade RESTful web services.',
    'Familiarity with containerized delivery environments (Docker, Kubernetes) and automated CI/CD pipelines (Git, Jenkins, GitLab CI).',
  ],
  otherRequirements: [
    "Bachelor's or Master's degree in Computer Science, Information Technology, or equivalent practical industry experience.",
    'Strong algorithmic problem-solving aptitude, sound knowledge of data structures, and comfort working in an agile two-week sprint environment.',
    'Effective verbal and technical written communication skills for cross-team architectural reviews.',
  ],
};

function responsibilitiesFor(job) {
  const [s0, s1] = job.skills;
  switch (job.department) {
    case 'Quality Assurance':
      return [
        `**Design and maintain** test suites and automation frameworks using ${s0} and ${s1}.`,
        '**Plan and execute** functional, regression, and integration testing across releases.',
        '**Collaborate with developers and product owners** to define acceptance criteria and catch defects early.',
        '**Report and track** defects, test coverage, and quality metrics for every sprint.',
      ];
    case 'Data':
      return [
        `**Build and maintain** reliable data pipelines and models using ${s0} and ${s1}.`,
        '**Ensure data quality**, lineage, and performance across analytics and reporting workloads.',
        '**Partner with product and engineering teams** to turn business questions into measurable data solutions.',
        '**Document and monitor** datasets, jobs, and dashboards used across the organization.',
      ];
    case 'Product & Analytics':
      return [
        `**Analyse and interpret** business data using ${s0} and ${s1} to guide product and operations decisions.`,
        '**Gather and document requirements** from stakeholders and translate them into clear deliverables.',
        '**Track delivery and outcomes** against agreed milestones, reporting progress and risks.',
        '**Collaborate with engineering, design, and operations teams** to improve processes and customer experience.',
      ];
    default:
      return [
        `**Design, build, and maintain** reliable, well-tested solutions using ${s0} and ${s1}.`,
        '**Collaborate with cross-functional teams** including product managers, QA engineers, and infrastructure specialists to deliver sprint commitments.',
        '**Participate in code and design reviews** and contribute to engineering standards and documentation.',
        '**Monitor and improve** the performance, security, and reliability of production systems.',
      ];
  }
}

function buildGeneric(job) {
  const [s0, s1, s2, s3] = job.skills;
  const [minYears, maxYears] = job.experience.match(/\d+/g) || [];
  return {
    department: job.department,
    about: `We are looking for a ${job.title} to join our ${job.department} team in ${job.location}. You will work with ${s0}, ${s1}, and related tools to deliver reliable, high-quality outcomes for our recruitment platform and its enterprise customers, collaborating closely with cross-functional teams in an agile environment.`,
    responsibilities: responsibilitiesFor(job),
    requiredSkills: [
      `${minYears} to ${maxYears} years of hands-on experience in **${job.title}** or closely related roles.`,
      `Working knowledge of **${s0}**, **${s1}**, **${s2}**, and **${s3}**.`,
      'Strong analytical and problem-solving skills with attention to detail.',
      'Experience working in agile teams using version control and collaborative delivery practices.',
    ],
    otherRequirements: [
      "Bachelor's or Master's degree in a relevant field, or equivalent practical industry experience.",
      'Comfortable working in an agile, fast-moving, and collaborative environment.',
      'Effective verbal and written communication skills for cross-team collaboration.',
    ],
  };
}

export function buildJobDetails(job) {
  const body = job.id === 'HS-2041' ? JAVA_BACKEND : buildGeneric(job);
  const isRemote = /remote/i.test(job.location);
  return {
    id: job.id,
    reqId: reqIdFor(job),
    title: job.title,
    listDepartment: job.department,
    group: GROUPS[job.department] || GROUPS.Engineering,
    location: isRemote ? job.location : `${job.location} (Hybrid)`,
    experience: job.experience.replace('-', ' - ').replace('years', 'Years'),
    employment: 'Full-time, Permanent',
    postedOn: job.postedOn,
    workModel: isRemote ? 'Fully Remote' : '3 Days In-Office',
    relocateTo: isRemote ? null : job.location,
    ...body,
  };
}
