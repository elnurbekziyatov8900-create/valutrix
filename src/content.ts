// Single source of truth for everything the site says about me.
// Components only render this data — edit here, not in JSX.

export const profile = {
  name: 'Elnurbek Ziyotov',
  first: 'Elnurbek',
  last: 'Ziyotov',
  handle: 'elnurbek',
  role: 'Python Backend Developer',
  location: 'Uzbekistan · UTC+5',
  email: 'elnurbekziyatov8900@gmail.com',
  phone: '+998773743212',
  phoneDisplay: '+998 77 374 32 12',
  telegram: 'https://t.me/americanuzbek',
  telegramHandle: '@americanuzbek',
  github: 'https://github.com/elnurbekziyatov8900-create',
  githubHandle: 'elnurbekziyatov8900-create',
  linkedin: 'https://www.linkedin.com/in/elnur-ziyatov-394b95419',
  university: 'PDP University',
  program: 'Software Development & Programming',
  year: 3,
};

export const tagline =
  'I build APIs, Telegram bots and AI-backed services in Python — and ship them in containers to real servers.';

export const about = [
  'Third-year Software Development student at PDP University who learns by shipping. Most of my work lives on the backend: FastAPI services, PostgreSQL schemas with Alembic migrations, async Telegram bots on aiogram, and Docker Compose environments that come up with one command.',
  'Lately I wire language models into real workflows — retrieval with Qdrant and BGE-M3 embeddings, Gemini for generation, Whisper for voice — and put things on servers with Nginx, pm2 and GitHub Actions on AWS EC2.',
];

export const focus = ['REST APIs', 'Data modelling', 'Async bots', 'RAG pipelines', 'Deployment'];

export type Level = 'core' | 'used' | 'learning';
export type StackGroup = { group: string; items: { name: string; level: Level }[] };

export const stack: StackGroup[] = [
  {
    group: 'languages',
    items: [
      { name: 'Python', level: 'core' },
      { name: 'SQL', level: 'core' },
      { name: 'JavaScript', level: 'used' },
      { name: 'TypeScript', level: 'used' },
      { name: 'HTML/CSS', level: 'core' },
    ],
  },
  {
    group: 'backend',
    items: [
      { name: 'FastAPI', level: 'core' },
      { name: 'Pydantic', level: 'core' },
      { name: 'SQLAlchemy', level: 'core' },
      { name: 'Alembic', level: 'core' },
      { name: 'AsyncIO', level: 'core' },
      { name: 'aiogram', level: 'core' },
      { name: 'APScheduler', level: 'core' },
      { name: 'Node.js', level: 'used' },
      { name: 'Express', level: 'used' },
      { name: 'Socket.IO', level: 'used' },
    ],
  },
  {
    group: 'data',
    items: [
      { name: 'PostgreSQL', level: 'core' },
      { name: 'Redis', level: 'used' },
      { name: 'MongoDB', level: 'used' },
      { name: 'Qdrant', level: 'used' },
      { name: 'Kafka', level: 'learning' },
    ],
  },
  {
    group: 'ai',
    items: [
      { name: 'Gemini API', level: 'core' },
      { name: 'RAG', level: 'used' },
      { name: 'BGE-M3', level: 'used' },
      { name: 'Whisper', level: 'used' },
      { name: 'n8n', level: 'learning' },
    ],
  },
  {
    group: 'infra',
    items: [
      { name: 'Docker', level: 'core' },
      { name: 'Docker Compose', level: 'core' },
      { name: 'Linux/SSH', level: 'used' },
      { name: 'Nginx', level: 'used' },
      { name: 'AWS EC2', level: 'used' },
      { name: 'GitHub Actions', level: 'used' },
      { name: 'pm2', level: 'used' },
      { name: 'Git', level: 'core' },
    ],
  },
  {
    group: 'frontend',
    items: [
      { name: 'React', level: 'used' },
      { name: 'Vite', level: 'used' },
      { name: 'EJS', level: 'used' },
    ],
  },
];

export type Project = {
  slug: string;
  name: string;
  kind: string;
  status: 'live' | 'shipped' | 'in progress';
  year: string;
  summary: string;
  built: string[];
  stack: string[];
  repo?: string;
};

const gh = (repo: string) => `${profile.github}/${repo}`;

export const projects: Project[] = [
  {
    slug: 'family-birthday-assistant',
    name: 'Family Birthday Assistant',
    kind: 'Telegram bot',
    status: 'live',
    year: '2026',
    summary:
      'A family Telegram bot that keeps everyone’s birthdays in PostgreSQL and posts a personalised greeting — with photo and music — to the right group every morning.',
    built: [
      'Multi-group schedules: each Telegram group owns its own birthday table',
      'Daily APScheduler job sends greetings with attached photo and audio',
      'Admin-only commands guarded by aiogram middleware',
      'Auto-migrates the stored chat ID when a group becomes a supergroup',
      'Alembic migrations, Docker Compose for bot + database',
      'Slow-command logging that never writes message text to logs',
    ],
    stack: ['Python', 'aiogram', 'PostgreSQL', 'SQLAlchemy', 'Alembic', 'APScheduler', 'AsyncIO', 'Docker Compose'],
    repo: gh('Birthday-Reminder-bot'),
  },
  {
    slug: 'ziyo-ai-bot',
    name: 'ZIYO AI Bot',
    kind: 'AI assistant',
    status: 'in progress',
    year: '2026',
    summary:
      'A Telegram assistant that answers from its own knowledge base: voice or text in, relevant context retrieved from a vector store, grounded answer out.',
    built: [
      'RAG pipeline: BGE-M3 embeddings stored and searched in Qdrant',
      'Gemini API generates answers grounded in retrieved context',
      'Voice messages transcribed with Whisper before retrieval',
      'FastAPI service layer behind the aiogram bot; Redis for fast state',
    ],
    stack: ['Python', 'aiogram', 'FastAPI', 'Gemini API', 'RAG', 'Qdrant', 'BGE-M3', 'Whisper', 'Redis', 'PostgreSQL'],
  },
  {
    slug: 'messenger',
    name: 'Messenger',
    kind: 'Real-time web app',
    status: 'shipped',
    year: '2026',
    summary:
      'A full-stack messaging app with private and group chats, media, voice notes and live presence — built on WebSockets.',
    built: [
      'JWT access + refresh tokens, refresh in an httpOnly cookie, silent renewal',
      'Password reset through email OTP',
      'Socket.IO events for typing, recording, delivered and seen states',
      'Replies, reactions, forwarding, edit and delete-for-everyone',
      'Media and voice uploads via Cloudinary; Redis with in-memory fallback',
    ],
    stack: ['Node.js', 'Express', 'Socket.IO', 'MongoDB', 'Redis', 'React', 'JavaScript'],
    repo: gh('messenger-app'),
  },
  {
    slug: 'texstyle-portal',
    name: 'TexStyle B2B Portal',
    kind: 'Trade portal',
    status: 'shipped',
    year: '2026',
    summary:
      'A wholesale trade portal for a textile company: product catalogue with live stock, retailer accounts and order fulfilment in one server-rendered app.',
    built: [
      'ERP / CRM / WMS modules: catalogue + stock, retailer accounts, orders',
      'Server-side rendering with EJS plus a JSON API',
      'Session auth with bcrypt-hashed passwords',
      'Deployed to AWS EC2 (Ubuntu) behind Nginx, kept alive by pm2',
      'GitHub Actions workflow deploys on push; Docker image for local runs',
    ],
    stack: ['Node.js', 'Express', 'EJS', 'Nginx', 'AWS EC2', 'pm2', 'GitHub Actions', 'Docker', 'Linux/SSH'],
    repo: gh('texstyle-portal'),
  },
  {
    slug: 'ielts-zone',
    name: 'IELTS ZONE',
    kind: 'Learning platform',
    status: 'in progress',
    year: '2026',
    summary:
      'An IELTS preparation platform: structured lessons and assessments, role-based access, and AI-assisted practice on top of an API-first backend.',
    built: [
      'API-first FastAPI backend with Pydantic contracts',
      'Role-based access and structured learning workflows',
      'Lessons and assessments modelled in PostgreSQL',
      'AI tutor for practice, built on an LLM API',
    ],
    stack: ['Python', 'FastAPI', 'Pydantic', 'PostgreSQL', 'Redis', 'Docker'],
  },
  {
    slug: 'marketplace',
    name: 'Marketplace',
    kind: 'Microservices',
    status: 'in progress',
    year: '2026',
    summary:
      'A marketplace split into independent services behind an API gateway, to practise service boundaries and asynchronous communication.',
    built: [
      'API gateway routing to product, user, order and notification services',
      'Each service owns its data; HTTP between services where a reply is needed',
      'Kafka events for flows that don’t need an immediate answer',
      'Whole system runs locally with Docker Compose',
    ],
    stack: ['Python', 'FastAPI', 'PostgreSQL', 'Redis', 'Kafka', 'Docker Compose'],
  },
];

// Real HEAD commits of my public repositories, newest first.
export const history = [
  { sha: 'ba0e935', date: 'Nov 2026', repo: 'Birthday-Reminder-bot', msg: 'family birthday assistant — multi-group schedules, daily greetings', tag: 'HEAD -> main' },
  { sha: 'dd2d161', date: 'Oct 2026', repo: 'valutrix', msg: 'this site' },
  { sha: '2bebfa0', date: 'Jun 2026', repo: 'texstyle-portal', msg: 'B2B portal on EC2 — Nginx, pm2, deploy via GitHub Actions' },
  { sha: 'abf2608', date: 'Jun 2026', repo: 'texstyle-website', msg: 'company website, Dockerised, CI deploy' },
  { sha: '5f0864d', date: 'Jun 2026', repo: 'messenger-app', msg: 'real-time messenger — Socket.IO, JWT refresh, media' },
  { sha: '796ff9e', date: 'May 2026', repo: 'chat-app', msg: 'first Node.js chat app' },
  { sha: 'e34b344', date: 'Nov 2025', repo: 'menborkumusicbot', msg: 'first Telegram bot — music search, Dockerised', tag: 'root' },
];
