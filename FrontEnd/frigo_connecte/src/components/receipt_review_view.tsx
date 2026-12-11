import React, { useState } from 'react';
import {
  ActivityIndicator,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Feather } from '@expo/vector-icons';
import { Colors } from '../constants/theme';
import { getItemIcon } from '../constants/itemIcon';
import { canAdjustQuantity, describeQuantity } from '../utils/quantity';
import type { ScannedItemPayload } from './receipt_scanner_view';

interface ReceiptReviewViewProps {
  items: ScannedItemPayload[];
  store?: string | null;
  hasWarnings?: boolean;
  onBack: () => void;
  onConfirm: (items: ScannedItemPayload[]) => Promise<void> | void;
}

interface ReviewRow {
  key: string;
  item: ScannedItemPayload;
  selected: boolean;
}

const lightColors =
  (Colors as unknown as { light?: Record<string, string> }).light ??
  (Colors as unknown as Record<string, string>);
const primaryColor = lightColors.tint ?? lightColors.primary ?? '#1E7A53';
const textColor = lightColors.text ?? '#11261E';
const backgroundColor = '#F6F9F7';

export function ReceiptReviewView({
  items,
  store,
  hasWarnings = false,
  onBack,
  onConfirm,
}: ReceiptReviewViewProps) {
  const [rows, setRows] = useState<ReviewRow[]>(() =>
    items.map((item, index) => ({ key: `${index}-${item.name}`, item, selected: true }))
  );
  const [submitting, setSubmitting] = useState<boolean>(false);

  const selectedRows = rows.filter((row) => row.selected);
  const allSelected = selectedRows.length === rows.length;

  const toggleRow = (key: string) => {
    if (submitting) return;
    setRows((current) =>
      current.map((row) => (row.key === key ? { ...row, selected: !row.selected } : row))
    );
  };

  const toggleAll = () => {
    if (submitting) return;
    setRows((current) => current.map((row) => ({ ...row, selected: !allSelected })));
  };

  const changeQuantity = (key: string, delta: number) => {
    if (submitting) return;
    setRows((current) =>
      current.map((row) => {
        if (row.key !== key) return row;
        const next = Math.max(1, Math.round(row.item.quantity ?? 1) + delta);
        return { ...row, item: { ...row.item, quantity: next } };
      })
    );
  };

  const handleConfirm = async () => {
    if (selectedRows.length === 0 || submitting) return;
    setSubmitting(true);
    try {
      await onConfirm(selectedRows.map((row) => row.item));
    } finally {
      setSubmitting(false);
    }
  };

  const addLabel =
    selectedRows.length === 0
      ? 'Sélectionnez au moins un produit'
      : selectedRows.length === 1
      ? 'Ajouter 1 produit au frigo'
      : `Ajouter ${selectedRows.length} produits au frigo`;

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="dark-content" />

      <View style={styles.header}>
        <TouchableOpacity style={styles.backButton} onPress={onBack} disabled={submitting}>
          <Feather name="chevron-left" size={18} color={textColor} />
          <Text style={styles.backButtonText}>Nouvelle photo</Text>
        </TouchableOpacity>

        <Text style={styles.title}>Produits trouvés</Text>
        <Text style={styles.subtitle}>
          {store ? `${store} · ` : ''}
          {rows.length} produit{rows.length > 1 ? 's' : ''} sur le ticket. Décochez ceux que vous
          ne voulez pas ajouter.
        </Text>

        {hasWarnings && (
          <Text style={styles.warningText}>
            Certaines lignes sont peu sûres : vérifiez la liste avant d&apos;ajouter.
          </Text>
        )}

        <TouchableOpacity onPress={toggleAll} disabled={submitting}>
          <Text style={styles.toggleAllText}>
            {allSelected ? 'Tout désélectionner' : 'Tout sélectionner'}
          </Text>
        </TouchableOpacity>
      </View>

      <ScrollView
        style={styles.list}
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
      >
        {rows.map((row) => {
          const { item, selected } = row;
          const adjustable = canAdjustQuantity(item.unit);
          const quantity = item.quantity ?? 1;
          const showRaw =
            !!item.raw && item.raw.trim().toLowerCase() !== item.name.trim().toLowerCase();

          return (
            <TouchableOpacity
              key={row.key}
              activeOpacity={0.8}
              style={[styles.row, !selected && styles.rowOff]}
              onPress={() => toggleRow(row.key)}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: selected }}
              accessibilityLabel={item.name}
            >
              <View style={[styles.checkbox, selected && styles.checkboxOn]}>
                {selected && <Feather name="check" size={14} color="#FFFFFF" />}
              </View>

              <Text style={styles.rowEmoji}>
                {item.icon && item.icon !== '📦' ? item.icon : getItemIcon(item.name)}
              </Text>

              <View style={styles.rowText}>
                <Text style={styles.rowName} numberOfLines={2}>
                  {item.name}
                </Text>
                {showRaw && (
                  <Text style={styles.rowRaw} numberOfLines={1}>
                    Ticket : {item.raw}
                  </Text>
                )}
              </View>

              {adjustable && selected ? (
                <View style={styles.stepper}>
                  <TouchableOpacity
                    style={styles.stepperBtn}
                    onPress={() => changeQuantity(row.key, -1)}
                    disabled={quantity <= 1}
                    accessibilityLabel={`Moins de ${item.name}`}
                  >
                    <Feather name="minus" size={14} color={quantity <= 1 ? '#B7C2BC' : textColor} />
                  </TouchableOpacity>
                  <Text style={styles.stepperValue}>{Math.round(quantity)}</Text>
                  <TouchableOpacity
                    style={styles.stepperBtn}
                    onPress={() => changeQuantity(row.key, 1)}
                    accessibilityLabel={`Plus de ${item.name}`}
                  >
                    <Feather name="plus" size={14} color={textColor} />
                  </TouchableOpacity>
                </View>
              ) : (
                <Text style={styles.quantityText}>{describeQuantity(quantity, item.unit)}</Text>
              )}
            </TouchableOpacity>
          );
        })}
      </ScrollView>

      <View style={styles.footer}>
        <TouchableOpacity
          style={[
            styles.primaryBtn,
            (selectedRows.length === 0 || submitting) && styles.disabled,
          ]}
          onPress={handleConfirm}
          disabled={selectedRows.length === 0 || submitting}
        >
          {submitting ? (
            <ActivityIndicator size="small" color="#FFFFFF" />
          ) : (
            <Text style={styles.primaryBtnText}>{addLabel}</Text>
          )}
        </TouchableOpacity>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor,
  },
  header: {
    paddingHorizontal: 20,
    paddingTop: 12,
  },
  backButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    alignSelf: 'flex-start',
    paddingVertical: 8,
    paddingHorizontal: 14,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#E2EAE5',
    marginBottom: 14,
  },
  backButtonText: {
    fontSize: 14,
    fontWeight: '600',
    color: textColor,
    marginLeft: 4,
  },
  title: {
    fontSize: 28,
    fontWeight: '800',
    color: textColor,
  },
  subtitle: {
    fontSize: 14,
    color: '#5C6B64',
    marginTop: 4,
  },
  warningText: {
    fontSize: 13,
    color: '#B26A00',
    marginTop: 8,
  },
  toggleAllText: {
    fontSize: 14,
    fontWeight: '600',
    color: primaryColor,
    marginTop: 12,
    marginBottom: 8,
  },
  list: {
    flex: 1,
  },
  listContent: {
    paddingHorizontal: 20,
    paddingBottom: 16,
    gap: 8,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#E2EAE5',
    paddingVertical: 12,
    paddingHorizontal: 12,
    gap: 10,
  },
  rowOff: {
    opacity: 0.5,
  },
  checkbox: {
    width: 24,
    height: 24,
    borderRadius: 12,
    borderWidth: 2,
    borderColor: '#B7C2BC',
    alignItems: 'center',
    justifyContent: 'center',
  },
  checkboxOn: {
    backgroundColor: primaryColor,
    borderColor: primaryColor,
  },
  rowEmoji: {
    fontSize: 26,
  },
  rowText: {
    flex: 1,
  },
  rowName: {
    fontSize: 15,
    fontWeight: '700',
    color: textColor,
  },
  rowRaw: {
    fontSize: 12,
    color: '#8A978F',
    marginTop: 2,
  },
  quantityText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#5C6B64',
  },
  stepper: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  stepperBtn: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#EEF3F0',
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepperValue: {
    minWidth: 22,
    textAlign: 'center',
    fontSize: 15,
    fontWeight: '700',
    color: textColor,
  },
  footer: {
    paddingHorizontal: 20,
    paddingTop: 8,
    paddingBottom: 16,
  },
  primaryBtn: {
    backgroundColor: primaryColor,
    borderRadius: 24,
    paddingVertical: 15,
    alignItems: 'center',
  },
  primaryBtnText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '700',
  },
  disabled: {
    opacity: 0.5,
  },
});
