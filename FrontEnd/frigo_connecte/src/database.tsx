import * as SQLite from 'expo-sqlite';

export interface FridgeItem {
  id: number;
  name: string;
  icon: string;
  days_left: number;
}

let db: SQLite.SQLiteDatabase | null = null;

export const initDatabase = async (): Promise<void> => {
  db = await SQLite.openDatabaseAsync('fridge.db');

  await db.execAsync(`
    CREATE TABLE IF NOT EXISTS items (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      icon TEXT NOT NULL,
      days_left INTEGER NOT NULL
    );
  `);

  const firstRow = await db.getFirstAsync<{ count: number }>(
    'SELECT COUNT(*) as count FROM items'
  );

  if (firstRow && firstRow.count === 0) {
    await db.execAsync(`
      INSERT INTO items (name, icon, days_left) VALUES
      ('Greek yogurt', '🥣', 2),
      ('Spinach', '🥬', 3),
      ('Chicken breast', '🍗', 1),
      ('Eggs', '🥚', 12),
      ('Carrots', '🥕', 9),
      ('Butter', '🧈', 20),
      ('Milk', '🥛', 6),
      ('Tomatoes', '🍅', 5),
      ('Cheese', '🧀', 14);
    `);
  }
};

export const getItems = async (sortByExpiry: boolean = true): Promise<FridgeItem[]> => {
  if (!db) await initDatabase();
  const orderClause = sortByExpiry ? 'ORDER BY days_left ASC' : 'ORDER BY id DESC';
  return await db!.getAllAsync<FridgeItem>(`SELECT * FROM items ${orderClause}`);
};

export const addItemToDb = async (
  name: string,
  icon: string = '📦',
  daysLeft: number = 7
): Promise<number> => {
  if (!db) await initDatabase();
  const result = await db!.runAsync(
    'INSERT INTO items (name, icon, days_left) VALUES (?, ?, ?)',
    [name, icon, daysLeft]
  );
  return result.lastInsertRowId;
};

export const updateItemDays = async (id: number, daysLeft: number): Promise<void> => {
  if (!db) await initDatabase();
  await db!.runAsync('UPDATE items SET days_left = ? WHERE id = ?', [daysLeft, id]);
};