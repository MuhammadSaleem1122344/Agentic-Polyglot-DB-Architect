import { DatabaseId, SchemaFormat } from './types';

export interface SchemaPreset {
  id: string;
  label: string;
  format: SchemaFormat;
  recommendedDbs: DatabaseId[];
  intent: string;
  schema: string;
}

export const SCHEMA_PRESETS: SchemaPreset[] = [
  {
    id: 'ecommerce',
    label: 'E-Commerce Polyglot (SQL)',
    format: 'sql',
    recommendedDbs: ['postgresql', 'mongodb', 'redis', 'clickhouse'],
    intent: 'Top spending customers and hourly order funnel analytics',
    schema: `CREATE TABLE users (
  id UUID PRIMARY KEY,
  email VARCHAR(255) UNIQUE NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  tier VARCHAR(40) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE product_catalog (
  id UUID PRIMARY KEY,
  sku VARCHAR(64) UNIQUE NOT NULL,
  title VARCHAR(200) NOT NULL,
  attributes JSONB NOT NULL,
  price NUMERIC(12, 2) NOT NULL
);

CREATE TABLE orders (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id),
  status VARCHAR(40) NOT NULL,
  total_amount NUMERIC(12, 2) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_items (
  id UUID PRIMARY KEY,
  order_id UUID NOT NULL REFERENCES orders(id),
  product_id UUID NOT NULL REFERENCES product_catalog(id),
  quantity INT NOT NULL,
  unit_price NUMERIC(12, 2) NOT NULL
);

CREATE TABLE order_events (
  id BIGINT PRIMARY KEY,
  order_id UUID NOT NULL REFERENCES orders(id),
  event_type VARCHAR(60) NOT NULL,
  metadata JSONB,
  created_at TIMESTAMPTZ NOT NULL
);`,
  },
  {
    id: 'rag_saas',
    label: 'AI RAG + Social Graph (Prisma)',
    format: 'prisma',
    recommendedDbs: ['postgresql', 'pgvector', 'neo4j', 'redis'],
    intent: 'Semantic chunk search filtered by workspace membership',
    schema: `model Workspace {
  id        String   @id
  slug      String   @unique
  plan      String
  createdAt DateTime
}

model User {
  id          String @id
  email       String @unique
  workspaceId String
  workspace   Workspace @relation(fields: [workspaceId], references: [id])
}

model UserFollowEdge {
  id         String @id
  followerId String
  followeeId String
  follower   User @relation(fields: [followerId], references: [id])
  followee   User @relation(fields: [followeeId], references: [id])
}

model DocumentEmbedding {
  id          String @id
  workspaceId String
  chunkText   String
  embedding   Vector
  workspace   Workspace @relation(fields: [workspaceId], references: [id])
}`,
  },
  {
    id: 'fintech_dsl',
    label: 'FinTech Ledger (DSL)',
    format: 'dsl',
    recommendedDbs: ['postgresql', 'clickhouse', 'neo4j', 'redis'],
    intent: 'Detect multi-hop suspicious transfers and real-time account balance',
    schema: `Table accounts {
  id uuid [pk]
  owner_email string [unique]
  currency string
  balance decimal
  created_at timestamp
}

Table transactions {
  id uuid [pk]
  from_account_id uuid -> accounts.id
  to_account_id uuid -> accounts.id
  amount decimal
  status string
  created_at timestamp
}

Table fraud_events {
  id bigint [pk]
  transaction_id uuid -> transactions.id
  risk_score decimal
  signals json
  created_at timestamp
}`,
  },
];
