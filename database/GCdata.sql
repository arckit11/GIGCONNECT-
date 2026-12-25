-- MySQL schema for GigConnect, generated from gigconnect/models.py.
-- Optional: the app creates missing tables itself on start-up.

CREATE TABLE IF NOT EXISTS categories (
  id INTEGER NOT NULL AUTO_INCREMENT,
  category_name VARCHAR(255) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE (category_name)
);

CREATE TABLE IF NOT EXISTS users (
  id INTEGER NOT NULL AUTO_INCREMENT,
  name VARCHAR(255) NOT NULL,
  email VARCHAR(255) NOT NULL,
  username VARCHAR(255) NOT NULL,
  password VARCHAR(255) NOT NULL,
  home VARCHAR(255),
  user_type ENUM('client','freelancer') NOT NULL,
  headline VARCHAR(120) NOT NULL,
  bio TEXT NOT NULL,
  location VARCHAR(80) NOT NULL,
  skills VARCHAR(400) NOT NULL,
  hourly_rate INTEGER,
  available BOOL NOT NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  UNIQUE (email),
  UNIQUE (username)
);

CREATE TABLE IF NOT EXISTS messages (
  id INTEGER NOT NULL AUTO_INCREMENT,
  sender_id INTEGER NOT NULL,
  recipient_id INTEGER NOT NULL,
  body TEXT NOT NULL,
  created_at DATETIME NOT NULL,
  read_at DATETIME,
  PRIMARY KEY (id),
  FOREIGN KEY(sender_id) REFERENCES users (id) ON DELETE CASCADE,
  FOREIGN KEY(recipient_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_messages_recipient_id ON messages (recipient_id);

CREATE INDEX ix_messages_sender_id ON messages (sender_id);

CREATE TABLE IF NOT EXISTS portfolio_items (
  id INTEGER NOT NULL AUTO_INCREMENT,
  user_id INTEGER NOT NULL,
  title VARCHAR(100) NOT NULL,
  description VARCHAR(500) NOT NULL,
  url VARCHAR(255) NOT NULL,
  PRIMARY KEY (id),
  FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_portfolio_items_user_id ON portfolio_items (user_id);

CREATE TABLE IF NOT EXISTS projects (
  id INTEGER NOT NULL AUTO_INCREMENT,
  client_id INTEGER NOT NULL,
  freelancer_id INTEGER,
  category_id INTEGER NOT NULL,
  title VARCHAR(120) NOT NULL,
  description TEXT NOT NULL,
  budget INTEGER NOT NULL,
  status ENUM('open','in_progress','completed','cancelled') NOT NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  FOREIGN KEY(client_id) REFERENCES users (id) ON DELETE CASCADE,
  FOREIGN KEY(freelancer_id) REFERENCES users (id) ON DELETE SET NULL,
  FOREIGN KEY(category_id) REFERENCES categories (id)
);

CREATE INDEX ix_projects_category_id ON projects (category_id);

CREATE INDEX ix_projects_client_id ON projects (client_id);

CREATE INDEX ix_projects_freelancer_id ON projects (freelancer_id);

CREATE INDEX ix_projects_status ON projects (status);

CREATE TABLE IF NOT EXISTS saved_freelancers (
  client_id INTEGER NOT NULL,
  freelancer_id INTEGER NOT NULL,
  PRIMARY KEY (client_id, freelancer_id),
  FOREIGN KEY(client_id) REFERENCES users (id) ON DELETE CASCADE,
  FOREIGN KEY(freelancer_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS user_categories (
  user_id INTEGER NOT NULL,
  category_id INTEGER NOT NULL,
  PRIMARY KEY (user_id, category_id),
  FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
  FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS proposals (
  id INTEGER NOT NULL AUTO_INCREMENT,
  project_id INTEGER NOT NULL,
  freelancer_id INTEGER NOT NULL,
  cover_letter TEXT NOT NULL,
  bid INTEGER NOT NULL,
  status ENUM('pending','accepted','declined','withdrawn') NOT NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  UNIQUE (project_id, freelancer_id),
  FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE,
  FOREIGN KEY(freelancer_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_proposals_freelancer_id ON proposals (freelancer_id);

CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER NOT NULL AUTO_INCREMENT,
  project_id INTEGER NOT NULL,
  reviewer_id INTEGER NOT NULL,
  freelancer_id INTEGER NOT NULL,
  rating INTEGER NOT NULL,
  comment VARCHAR(1000) NOT NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  UNIQUE (project_id),
  FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE,
  FOREIGN KEY(reviewer_id) REFERENCES users (id) ON DELETE CASCADE,
  FOREIGN KEY(freelancer_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_reviews_freelancer_id ON reviews (freelancer_id);

INSERT IGNORE INTO categories (category_name) VALUES ('Web Development');
INSERT IGNORE INTO categories (category_name) VALUES ('App Development');
INSERT IGNORE INTO categories (category_name) VALUES ('Game Development');
INSERT IGNORE INTO categories (category_name) VALUES ('Graphic Design');
INSERT IGNORE INTO categories (category_name) VALUES ('Content Writing');
INSERT IGNORE INTO categories (category_name) VALUES ('UI/UX Design');
