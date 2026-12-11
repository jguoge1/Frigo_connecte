const KEYWORD_ICONS: Array<{ keywords: string[]; icon: string }> = [
  // Produits laitiers & œufs
  { keywords: ['lait', 'milk'], icon: '🥛' },
  { keywords: ['yaourt', 'yogourt', 'skyr', 'fromage blanc', 'petit suisse'], icon: '🥣' },
  { keywords: ['fromage', 'comte', 'emmental', 'gruyere', 'camembert', 'mozzarella', 'cheddar'], icon: '🧀' },
  { keywords: ['beurre', 'margarine', 'creme'], icon: '🧈' },
  { keywords: ['oeuf', 'oeufs'], icon: '🥚' },

  // Viandes, poissons & protéines
  { keywords: ['poulet', 'dinde', 'volaille', 'blanc de poulet'], icon: '🍗' },
  { keywords: ['boeuf', 'steak', 'viande', 'hache', 'porc', 'jambon', 'lardon', 'saucisse'], icon: '🥩' },
  { keywords: ['saumon', 'thon', 'poisson', 'cabillaud', 'truite', 'sardine'], icon: '🐟' },
  { keywords: ['crevette', 'fruits de mer', 'moule'], icon: '🦐' },

  // Légumes
  { keywords: ['tomate', 'tomates'], icon: '🍅' },
  { keywords: ['carotte', 'carottes'], icon: '🥕' },
  { keywords: ['salade', 'laitue', 'epinard', 'roquette', 'mache', 'chou', 'brocoli', 'courgette', 'concombre', 'poireau', 'haricot vert'], icon: '🥬' },
  { keywords: ['pomme de terre', 'patate'], icon: '🥔' },
  { keywords: ['oignon', 'ail', 'echalote'], icon: '🧅' },
  { keywords: ['champignon'], icon: '🍄' },
  { keywords: ['avocat'], icon: '🥑' },
  { keywords: ['poivron', 'piment'], icon: '🫑' },
  { keywords: ['mais'], icon: '🌽' },

  // Fruits
  { keywords: ['pomme', 'pommes'], icon: '🍎' },
  { keywords: ['banane', 'bananes'], icon: '🍌' },
  { keywords: ['fraise', 'fraises', 'framboise', 'myrtille', 'fruits rouges'], icon: '🍓' },
  { keywords: ['orange', 'clementine', 'mandarine'], icon: '🍊' },
  { keywords: ['citron'], icon: '🍋' },
  { keywords: ['raisin'], icon: '🍇' },
  { keywords: ['pasteque', 'melon'], icon: '🍉' },
  { keywords: ['peche', 'abricot', 'nectarine'], icon: '🍑' },
  { keywords: ['poire'], icon: '🍐' },

  // Boissons & sauces
  { keywords: ['jus', 'soda', 'cola', 'limonade', 'the glace'], icon: '🧃' },
  { keywords: ['eau'], icon: '💧' },
  { keywords: ['biere'], icon: '🍺' },
  { keywords: ['vin'], icon: '🍷' },
  { keywords: ['sauce', 'ketchup', 'mayonnaise', 'moutarde', 'pesto'], icon: '🫙' },

  // Boulangerie, plats & desserts
  { keywords: ['pain', 'baguette', 'brioche', 'pain de mie'], icon: '🥖' },
  { keywords: ['pate', 'pates', 'spaghetti', 'riz', 'nouille'], icon: '🍝' },
  { keywords: ['pizza'], icon: '🍕' },
  { keywords: ['gateau', 'tarte', 'dessert', 'chocolat', 'glace'], icon: '🍰' },
];

const normalizeText = (text: string): string =>
  text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .trim();

export function getItemIcon(itemName: string): string {
  const normalized = normalizeText(itemName);
  if (!normalized) return '📦';

  for (const entry of KEYWORD_ICONS) {
    if (entry.keywords.some((kw) => normalized.includes(kw))) {
      return entry.icon;
    }
  }

  return '📦';
}