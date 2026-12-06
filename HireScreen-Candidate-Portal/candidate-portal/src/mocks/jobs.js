// Mock open jobs (phase 1). First 9 rows are the prototype's sample content; the rest fill pages 2 and 3.
// Only fields the public Job Board Service would expose. No internal/HR data.
export const JOBS = [
  { id: 'HS-2041', title: 'Java Developer (Backend)', department: 'Engineering', location: 'Bengaluru', experience: '3-6 years', experienceBucket: '3-6', postedOn: '2026-11-12', skills: ['Java', 'Spring Boot', 'Microservices', 'PostgreSQL'] },
  { id: 'HS-2038', title: 'Senior QA Automation Engineer', department: 'Quality Assurance', location: 'Pune', experience: '5-8 years', experienceBucket: '6-9', postedOn: '2026-11-10', skills: ['Selenium', 'TestNG', 'Java', 'REST Assured'] },
  { id: 'HS-2032', title: 'Data Engineer II', department: 'Data', location: 'Hyderabad', experience: '4-7 years', experienceBucket: '3-6', postedOn: '2026-11-08', skills: ['Python', 'Apache Spark', 'Airflow', 'Snowflake'] },
  { id: 'HS-2029', title: 'Business Analyst - Operations', department: 'Product & Analytics', location: 'Gurugram', experience: '3-5 years', experienceBucket: '3-6', postedOn: '2026-11-06', skills: ['SQL', 'Jira', 'Confluence', 'Agile'] },
  { id: 'HS-2024', title: 'Frontend Engineer (React/TypeScript)', department: 'Engineering', location: 'Bengaluru', experience: '2-5 years', experienceBucket: '3-6', postedOn: '2026-11-04', skills: ['React', 'TypeScript', 'Tailwind CSS', 'Redux'] },
  { id: 'HS-2018', title: 'Lead DevOps Engineer', department: 'Engineering', location: 'Pune', experience: '7-10 years', experienceBucket: '6-9', postedOn: '2026-11-02', skills: ['AWS', 'Kubernetes', 'Terraform', 'Docker'] },
  { id: 'HS-2011', title: 'Database Administrator (PostgreSQL)', department: 'Engineering', location: 'Hyderabad', experience: '4-6 years', experienceBucket: '3-6', postedOn: '2026-10-28', skills: ['PostgreSQL', 'Performance Tuning', 'Linux', 'High Availability'] },
  { id: 'HS-2004', title: 'Product Operations Specialist', department: 'Product & Analytics', location: 'Gurugram', experience: '2-4 years', experienceBucket: '3-6', postedOn: '2026-10-25', skills: ['Data Analysis', 'Process Mapping', 'Excel', 'SOP'] },
  { id: 'HS-1996', title: 'SDET I (Mobile Testing)', department: 'Quality Assurance', location: 'Bengaluru', experience: '1-3 years', experienceBucket: '0-2', postedOn: '2026-10-20', skills: ['Appium', 'Java', 'Android', 'iOS Testing'] },

  { id: 'HS-1990', title: 'Backend Engineer (Node.js)', department: 'Engineering', location: 'Bengaluru', experience: '3-6 years', experienceBucket: '3-6', postedOn: '2026-10-18', skills: ['Node.js', 'TypeScript', 'MongoDB', 'AWS'] },
  { id: 'HS-1984', title: 'Site Reliability Engineer', department: 'Engineering', location: 'Pune', experience: '4-7 years', experienceBucket: '3-6', postedOn: '2026-10-16', skills: ['Linux', 'Prometheus', 'Grafana', 'Kubernetes'] },
  { id: 'HS-1979', title: 'Data Analyst', department: 'Data', location: 'Gurugram', experience: '1-3 years', experienceBucket: '0-2', postedOn: '2026-10-15', skills: ['SQL', 'Power BI', 'Python', 'Excel'] },
  { id: 'HS-1975', title: 'Machine Learning Engineer', department: 'Data', location: 'Hyderabad', experience: '3-6 years', experienceBucket: '3-6', postedOn: '2026-10-14', skills: ['Python', 'PyTorch', 'MLOps', 'SQL'] },
  { id: 'HS-1968', title: 'Product Manager', department: 'Product & Analytics', location: 'Gurugram', experience: '6-9 years', experienceBucket: '6-9', postedOn: '2026-10-12', skills: ['Roadmapping', 'Analytics', 'Stakeholder Management', 'Agile'] },
  { id: 'HS-1962', title: 'QA Engineer (Manual & API)', department: 'Quality Assurance', location: 'Pune', experience: '2-4 years', experienceBucket: '3-6', postedOn: '2026-10-10', skills: ['Postman', 'SQL', 'Jira', 'API Testing'] },
  { id: 'HS-1955', title: 'Software Engineer II (Java)', department: 'Engineering', location: 'Remote - India', experience: '2-5 years', experienceBucket: '3-6', postedOn: '2026-10-08', skills: ['Java', 'Spring', 'Kafka', 'Redis'] },
  { id: 'HS-1949', title: 'Technical Support Engineer (L2)', department: 'Engineering', location: 'Gurugram', experience: '2-4 years', experienceBucket: '3-6', postedOn: '2026-10-06', skills: ['Linux', 'SQL', 'Troubleshooting', 'ITIL'] },
  { id: 'HS-1944', title: 'Data Engineer I', department: 'Data', location: 'Remote - India', experience: '1-3 years', experienceBucket: '0-2', postedOn: '2026-10-05', skills: ['Python', 'SQL', 'Airflow', 'dbt'] },

  { id: 'HS-1938', title: 'Senior Business Analyst', department: 'Product & Analytics', location: 'Bengaluru', experience: '6-9 years', experienceBucket: '6-9', postedOn: '2026-10-03', skills: ['SQL', 'Requirements Analysis', 'Tableau', 'Stakeholder Management'] },
  { id: 'HS-1931', title: 'Engineering Manager', department: 'Engineering', location: 'Bengaluru', experience: '10-14 years', experienceBucket: '10+', postedOn: '2026-10-01', skills: ['Leadership', 'Architecture', 'Hiring', 'Agile'] },
  { id: 'HS-1926', title: 'Automation Test Lead', department: 'Quality Assurance', location: 'Hyderabad', experience: '8-11 years', experienceBucket: '6-9', postedOn: '2026-09-29', skills: ['Selenium', 'CI/CD', 'Framework Design', 'Leadership'] },
  { id: 'HS-1920', title: 'Data Scientist', department: 'Data', location: 'Gurugram', experience: '3-6 years', experienceBucket: '3-6', postedOn: '2026-09-27', skills: ['Python', 'Statistics', 'Scikit-learn', 'SQL'] },
  { id: 'HS-1915', title: 'UX Designer', department: 'Product & Analytics', location: 'Pune', experience: '3-6 years', experienceBucket: '3-6', postedOn: '2026-09-25', skills: ['Figma', 'Prototyping', 'User Research', 'Design Systems'] },
  { id: 'HS-1909', title: 'Cloud Security Engineer', department: 'Engineering', location: 'Hyderabad', experience: '6-9 years', experienceBucket: '6-9', postedOn: '2026-09-22', skills: ['AWS', 'IAM', 'SIEM', 'Terraform'] },
];

