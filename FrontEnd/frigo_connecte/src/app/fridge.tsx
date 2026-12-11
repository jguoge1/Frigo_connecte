import React, { useState } from 'react';
import {
  Alert,
  ScrollView,
  useWindowDimensions,
  StatusBar,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import { Feather, Ionicons } from '@expo/vector-icons';
import { FridgeAddItem } from '../components/fridge_add_item';
import { FridgeItemCard } from '../components/fridge_item_card';
import { ItemDetailView } from '../components/fridge_item_details';
import { ScannedItemPayload } from '../components/receipt_scanner_view';
import { getItemIcon } from '../constants/itemIcon';
import { API_BASE_URL } from '../constants/api';
import { Colors } from '../constants/theme';
import { FridgeItem, useFridge } from '../hooks/useFridge';
import { labelWithQuantity } from '../utils/quantity';

const lightColors =
  (Colors as unknown as { light?: Record<string, string> }).light ??
  (Colors as unknown as Record<string, string>);
const primaryColor = lightColors.tint ?? lightColors.primary ?? '#1E7A53';
const textColor = lightColors.text ?? '#11261E';
const backgroundColor = '#F6F9F7';

const GRID_COLUMNS = 4;
const GRID_GAP = 8;
const SCREEN_PADDING = 18;

export default function FridgeInventoryScreen() {
  const router = useRouter();
  const { width: screenWidth } = useWindowDimensions();
  const cardWidth = Math.floor(
    (screenWidth - 2 * SCREEN_PADDING - (GRID_COLUMNS - 1) * GRID_GAP) / GRID_COLUMNS
  );
  const [showAddView, setShowAddView] = useState<boolean>(false);
  const [expiringExpanded, setExpiringExpanded] = useState<boolean>(true);
  const [fridgeExpanded, setFridgeExpanded] = useState<boolean>(true);
  const [selectedItem, setSelectedItem] = useState<FridgeItem | null>(null);

  const {
    expiringSoonItems,
    inFridgeItems,
    loading,
    error,
    addItem,
    addItems,
    updateDays,
    removeItem,
  } = useFridge(true);

  const handleAddFromView = async ({
    name,
    quantity,
    daysLeft,
    icon = '📦',
  }: {
    name: string;
    quantity: number;
    daysLeft: number;
    icon?: string;
  }): Promise<void> => {
    const label = quantity > 1 ? `${name} (x${quantity})` : name;
    await addItem(label, icon, daysLeft);
    setShowAddView(false);
  };

  // Receives only the articles the user kept on the review screen.
  const handleReceiptItems = async (items: ScannedItemPayload[]): Promise<void> => {
    const { added, failed } = await addItems(
      items.map((item) => ({
        name: labelWithQuantity(item.name, item.quantity, item.unit),
        icon: item.icon && item.icon !== '📦' ? item.icon : getItemIcon(item.name),
        daysLeft: item.daysLeft ?? 7,
      }))
    );
    if (failed > 0) {
      Alert.alert(
        'Ajout incomplet',
        `${added} produit(s) ajouté(s), ${failed} en erreur. Réessayez pour les produits manquants.`
      );
    }
  };

  const handleSaveDays = async (newDays: number): Promise<void> => {
    if (!selectedItem) return;
    await updateDays(selectedItem.id, newDays);
    setSelectedItem(null);
  };

  const handleDeleteItem = async (itemId: string, discarded: boolean): Promise<void> => {
    await removeItem(itemId, discarded);
    setSelectedItem(null);
  };

  if (showAddView) {
    return (
      <FridgeAddItem
        apiBaseUrl={API_BASE_URL}
        onBack={() => setShowAddView(false)}
        onAdd={handleAddFromView}
        onReceiptItems={handleReceiptItems}
      />
    );
  }

  if (selectedItem) {
    return (
      <ItemDetailView
        item={selectedItem}
        onBack={() => setSelectedItem(null)}
        onSave={handleSaveDays}
        onDelete={handleDeleteItem}
      />
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="dark-content" />

      <View style={styles.topRow}>
        <TouchableOpacity style={styles.backChip} onPress={() => router.back()}>
          <Feather name="chevron-left" size={18} color={textColor} />
          <Text style={styles.backChipText}>Accueil</Text>
        </TouchableOpacity>

        <View style={styles.topIconsRow}>
          <TouchableOpacity style={styles.iconCircle}>
            <Feather name="bell" size={20} color={textColor} />
          </TouchableOpacity>
          <TouchableOpacity style={[styles.iconCircle, styles.profileCircle]}>
            <Ionicons name="person" size={20} color={primaryColor} />
          </TouchableOpacity>
        </View>
      </View>

      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        <Text style={styles.mainTitle}>My fridge</Text>
        <Text style={styles.statusText}>
          {loading
            ? 'Chargement depuis l’API...'
            : error
            ? `Erreur API : ${error}`
            : 'Connecté à l’API'}
        </Text>

        <View style={styles.actionRow}>
          <TouchableOpacity
            style={styles.primaryButton}
            onPress={() => setShowAddView(true)}
          >
            <Text style={styles.primaryButtonText}>Scan a receipt</Text>
          </TouchableOpacity>
        </View>

        <View style={styles.sectionHeader}>
          <TouchableOpacity
            style={styles.sectionTitleWrapper}
            onPress={() => setExpiringExpanded(!expiringExpanded)}
          >
            <Ionicons
              name={expiringExpanded ? 'caret-down' : 'caret-forward'}
              size={12}
              color={textColor}
              style={styles.caretIcon}
            />
            <Text style={styles.sectionTitle}>Expiring soon</Text>
          </TouchableOpacity>
          <TouchableOpacity>
            <Text style={styles.seeAllText}>See all ›</Text>
          </TouchableOpacity>
        </View>

        {expiringExpanded && (
          <View style={styles.gridContainer}>
            {expiringSoonItems.map((item) => (
              <FridgeItemCard
                key={item.id}
                item={item}
                isExpiring
                onPress={setSelectedItem}
                width={cardWidth}
              />
            ))}
          </View>
        )}

        <View style={[styles.sectionHeader, styles.fridgeHeaderSpacing]}>
          <TouchableOpacity
            style={styles.sectionTitleWrapper}
            onPress={() => setFridgeExpanded(!fridgeExpanded)}
          >
            <Ionicons
              name={fridgeExpanded ? 'caret-down' : 'caret-forward'}
              size={12}
              color={textColor}
              style={styles.caretIcon}
            />
            <Text style={styles.sectionTitle}>In your fridge</Text>
          </TouchableOpacity>
        </View>

        {fridgeExpanded && (
          <View style={styles.gridContainer}>
            {inFridgeItems.map((item) => (
              <FridgeItemCard
                key={item.id}
                item={item}
                isExpiring={false}
                onPress={setSelectedItem}
                width={cardWidth}
              />
            ))}
          </View>
        )}
      </ScrollView>

      <TouchableOpacity
        style={styles.fabButton}
        onPress={() => setShowAddView(true)}
        accessibilityLabel="Ajouter un produit"
      >
        <Feather name="plus" size={28} color="#FFFFFF" />
      </TouchableOpacity>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor,
  },
  topRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingTop: 12,
  },
  backChip: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: '#E2EAE5',
  },
  backChipText: {
    fontSize: 13,
    fontWeight: '600',
    color: textColor,
    marginLeft: 2,
  },
  topIconsRow: {
    flexDirection: 'row',
    gap: 10,
  },
  iconCircle: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: '#FFFFFF',
    justifyContent: 'center',
    alignItems: 'center',
  },
  profileCircle: {
    backgroundColor: '#D6EBE0',
  },
  scroll: {
    flex: 1,
  },
  scrollContent: {
    paddingHorizontal: SCREEN_PADDING,
    paddingBottom: 140,
  },
  mainTitle: {
    fontSize: 32,
    fontWeight: '800',
    color: textColor,
    marginTop: 8,
  },
  statusText: {
    fontSize: 13,
    color: '#5C6B64',
    marginTop: 4,
    marginBottom: 18,
  },
  actionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 22,
  },
  primaryButton: {
    backgroundColor: primaryColor,
    paddingVertical: 11,
    paddingHorizontal: 20,
    borderRadius: 22,
  },
  primaryButtonText: {
    color: '#FFFFFF',
    fontWeight: '600',
    fontSize: 14,
  },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12,
  },
  fridgeHeaderSpacing: {
    marginTop: 18,
  },
  sectionTitleWrapper: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  caretIcon: {
    marginRight: 6,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: textColor,
  },
  seeAllText: {
    fontSize: 14,
    fontWeight: '600',
    color: primaryColor,
  },
  gridContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'flex-start',
    justifyContent: 'flex-start',
    // Fixed pixel gaps: a percentage `gap` made rows far apart and the scroll height wrong.
    columnGap: GRID_GAP,
    rowGap: GRID_GAP,
  },
  fabButton: {
    position: 'absolute',
    right: 20,
    bottom: 24,
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: primaryColor,
    justifyContent: 'center',
    alignItems: 'center',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.16,
    shadowRadius: 8,
    elevation: 8,
  },
});