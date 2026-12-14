CREATE TABLE IF NOT EXISTS Workspace (
  id VARCHAR(255) NOT NULL,
  slug VARCHAR(255) NOT NULL UNIQUE,
  plan VARCHAR(255) NOT NULL,
  createdAt TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS User (
  id VARCHAR(255) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  workspaceId VARCHAR(255) NOT NULL REFERENCES Workspace(id),
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS UserFollowEdge (
  id VARCHAR(255) NOT NULL,
  followerId VARCHAR(255) NOT NULL REFERENCES User(id),
  followeeId VARCHAR(255) NOT NULL REFERENCES User(id),
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS DocumentEmbedding (
  id VARCHAR(255) NOT NULL,
  workspaceId VARCHAR(255) NOT NULL REFERENCES Workspace(id),
  chunkText VARCHAR(255) NOT NULL,
  embedding VECTOR(1536) NOT NULL,
  PRIMARY KEY (id)
);

INSERT INTO Workspace (id, slug, plan, createdAt)
VALUES
  ('550e8400-e29b-41d4-2a08-000000000001', 'workspace-1', 'free', '2026-12-01T09:00:00Z'),
  ('550e8400-e29b-41d4-2a08-000000000002', 'workspace-2', 'starter', '2026-12-01T13:00:00Z'),
  ('550e8400-e29b-41d4-2a08-000000000003', 'workspace-3', 'pro', '2026-12-01T17:00:00Z');

INSERT INTO User (id, email, workspaceId)
VALUES
  ('550e8400-e29b-41d4-55f9-000000000001', 'aarav.sharma1@example.com', '550e8400-e29b-41d4-2a08-000000000001'),
  ('550e8400-e29b-41d4-55f9-000000000002', 'priya.verma2@example.com', '550e8400-e29b-41d4-2a08-000000000002'),
  ('550e8400-e29b-41d4-55f9-000000000003', 'zain.raza3@example.com', '550e8400-e29b-41d4-2a08-000000000003');

INSERT INTO UserFollowEdge (id, followerId, followeeId)
VALUES
  ('550e8400-e29b-41d4-0405-000000000001', '550e8400-e29b-41d4-55f9-000000000001', '550e8400-e29b-41d4-55f9-000000000001'),
  ('550e8400-e29b-41d4-0405-000000000002', '550e8400-e29b-41d4-55f9-000000000002', '550e8400-e29b-41d4-55f9-000000000002'),
  ('550e8400-e29b-41d4-0405-000000000003', '550e8400-e29b-41d4-55f9-000000000003', '550e8400-e29b-41d4-55f9-000000000003');

INSERT INTO DocumentEmbedding (id, workspaceId, chunkText, embedding)
VALUES
  ('550e8400-e29b-41d4-4388-000000000001', '550e8400-e29b-41d4-2a08-000000000001', 'Synthetic clinical/domain knowledge segment #1 for DocumentEmbedding.', '[0.0418, -0.1425, -0.0675, -0.083, 0.0709, 0.053]'),
  ('550e8400-e29b-41d4-4388-000000000002', '550e8400-e29b-41d4-2a08-000000000002', 'Synthetic clinical/domain knowledge segment #2 for DocumentEmbedding.', '[0.1177, -0.1239, -0.0234, -0.1411, -0.0844, 0.0016]'),
  ('550e8400-e29b-41d4-4388-000000000003', '550e8400-e29b-41d4-2a08-000000000003', 'Synthetic clinical/domain knowledge segment #3 for DocumentEmbedding.', '[-0.142, -0.0903, 0.045, 0.0135, -0.0839, 0.0268]');
