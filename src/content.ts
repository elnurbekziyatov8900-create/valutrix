// Single source of truth for everything the site says about me.
// Components only render this data — edit here, not in JSX.

export const profile = {
  name: 'Elnur Ziyatov',
  first: 'Elnur',
  last: 'Ziyatov',
  handle: 'elnur',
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
  // Put a portrait into public/ (e.g. public/photo.jpg) and set '/photo.jpg' to show it on the CV.
  photo: '/hacker.jpg',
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

// Plain-language résumé shown at /cv — first person, written for readers who don't code.
export const cv = {
  profile:
    'I’m Elnur, a Python backend developer and a third-year Software Development student at PDP University. I build the part of an application that users don’t see — servers, databases, APIs and AI assistants — and I put my projects online on real servers. I work mostly with FastAPI, PostgreSQL and Docker, and I deploy to AWS.',
  seeking: 'I’m looking for a backend developer role in a team where I can take real responsibility and keep growing.',
  expertise: [
    { name: 'Python', value: 92 },
    { name: 'FastAPI / REST APIs', value: 86 },
    { name: 'PostgreSQL / SQL', value: 82 },
    { name: 'Telegram bots', value: 88 },
    { name: 'Docker', value: 78 },
    { name: 'AI integration (LLM, RAG)', value: 72 },
    { name: 'Node.js / Express', value: 64 },
    { name: 'AWS · Nginx · Linux', value: 62 },
  ],
  tools: ['FastAPI', 'Pydantic', 'SQLAlchemy', 'PostgreSQL', 'Redis', 'Docker', 'Git', 'GitHub Actions', 'Qdrant', 'Gemini API', 'React'],
  projects: ['ielts-zone', 'ziyo-ai-bot', 'messenger', 'texstyle-portal'],
  // First-person summary + plain-language highlights per project for the document CV.
  entries: {
    'ielts-zone': {
      summary:
        'I’m building an online platform where students prepare for the IELTS exam: structured lessons, practice tests and an AI tutor, all running on a backend I designed.',
      points: [
        'I designed the API and the database for lessons, tests and student progress',
        'I set up different access levels for each user role',
        'I’m adding an AI tutor students can practise with',
      ],
    },
    'ziyo-ai-bot': {
      summary:
        'I’m building a Telegram AI assistant that answers questions from its own knowledge base instead of guessing.',
      points: [
        'I made it understand both text and voice messages',
        'I connected it to a search over its own documents, so answers stay grounded',
      ],
    },
    messenger: {
      summary: 'I built a full real-time messaging app with private and group chats, similar to Telegram.',
      points: [
        'I implemented chats with photos, videos, files and voice notes',
        'I added secure sign-in, password recovery by email, “typing…” and “seen” indicators',
      ],
    },
    'texstyle-portal': {
      summary: 'I built a wholesale trade portal for a textile company and published it on a real server.',
      points: [
        'Shops log in, browse the catalogue with live stock and place orders',
        'I deployed it to Amazon Web Services and set up automatic updates on every change',
      ],
    },
  } as Record<string, { summary: string; points: string[] }>,
  alsoBuilding: 'Marketplace — an online store split into independent services that I’m building to learn scalable architecture',
  education: [
    { place: 'PDP University', detail: 'Software Development & Programming', when: '3rd year · present' },
  ],
};

/* Home page sound: one track — the music from 1:08 with the "Your saviour is here"
   voice mixed in so the end of "here" lands on the bass hit at 4.9 s. */
export const sound = {
  src: '/home-sound.m4a',
  delayMs: 1000,
  turnOn: 'Turn sound on',
  turnOff: 'Turn sound off',
};
