import React, { useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Feather } from '@expo/vector-icons';
import { Colors } from '../constants/theme';
import { getItemIcon } from '../constants/itemIcon';
import { ReceiptScannerView, ScannedItemPayload } from './receipt_scanner_view';

interface FridgeAddItemProps {
  apiBaseUrl: string;
  onBack: () => void;
  onAdd: (payload: {
    name: string;
    quantity: number;
    daysLeft: number;
    icon?: string;
  }) => Promise<void> | void;
  onReceiptItems?: (items: ScannedItemPayload[]) => Promise<void> | void;
  onScanDate?: () => void;
}

const lightColors =
  (Colors as unknown as { light?: Record<string, string> }).light ??
  (Colors as unknown as Record<string, string>);
const primaryColor = lightColors.tint ?? lightColors.primary ?? '#1E7A53';
const textColor = lightColors.text ?? '#11261E';
const backgroundColor = '#F6F9F7';

const QUICK_DAYS = [
  { label: '+3j', days: 3 },
  { label: '+7j', days: 7 },
  { label: '+14j', days: 14 },
  { label: '+30j', days: 30 },
];

const formatDateFromToday = (days: number): string => {
  const d = new Date();
  d.setDate(d.getDate() + days);
  const dd = String(d.getDate()).padStart(2, '0');
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const yyyy = d.getFullYear();
  return `${dd}/${mm}/${yyyy}`;
};

const parseExpiryToDays = (rawDate: string, fallbackDays: number): number => {
  const trimmed = rawDate.trim();
  if (!trimmed) return fallbackDays;

  if (/^\d+$/.test(trimmed)) {
    return Math.max(0, parseInt(trimmed, 10));
  }

  let targetDate: Date | null = null;
  const frMatch = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(trimmed);
  if (frMatch) {
    targetDate = new Date(
      parseInt(frMatch[3], 10),
      parseInt(frMatch[2], 10) - 1,
      parseInt(frMatch[1], 10)
    );
  } else {
    const parsed = new Date(trimmed);
    if (!isNaN(parsed.getTime())) {
      targetDate = parsed;
    }
  }

  if (!targetDate || isNaN(targetDate.getTime())) return fallbackDays;

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  targetDate.setHours(0, 0, 0, 0);
  return Math.max(
    0,
    Math.round((targetDate.getTime() - today.getTime()) / (1000 * 60 * 60 * 24))
  );
};

export function FridgeAddItem({
  apiBaseUrl,
  onBack,
  onAdd,
  onReceiptItems,
  onScanDate,
}: FridgeAddItemProps) {
  const [scannerOpen, setScannerOpen] = useState<boolean>(false);
  const [name, setName] = useState<string>('');
  const [quantityText, setQuantityText] = useState<string>('1');
  const [selectedQuickDays, setSelectedQuickDays] = useState<number>(7);
  const [expiryText, setExpiryText] = useState<string>(() => formatDateFromToday(7));
  const [submitting, setSubmitting] = useState<boolean>(false);

  if (scannerOpen) {
    return (
      <ReceiptScannerView
        apiBaseUrl={apiBaseUrl}
        onBack={() => setScannerOpen(false)}
        onItemsExtracted={async (items) => {
          if (onReceiptItems) {
            await onReceiptItems(items);
          }
          setScannerOpen(false);
          onBack();
        }}
      />
    );
  }

  const handleSelectQuickDays = (days: number) => {
    setSelectedQuickDays(days);
    setExpiryText(formatDateFromToday(days));
  };

  const handleExpiryChange = (text: string) => {
    setExpiryText(text);
    setSelectedQuickDays(-1);
  };

  const handleSubmit = async () => {
    if (!name.trim() || submitting) return;
    setSubmitting(true);
    try {
      const parsedQty = parseInt(quantityText, 10);
      const quantity = !isNaN(parsedQty) && parsedQty > 0 ? parsedQty : 1;
      const fallback = selectedQuickDays >= 0 ? selectedQuickDays : 7;
      const daysLeft = parseExpiryToDays(expiryText, fallback);
      await onAdd({
        name: name.trim(),
        quantity,
        daysLeft,
        icon: getItemIcon(name),
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="dark-content" />

      <KeyboardAvoidingView
        style={styles.flexOne}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          contentContainerStyle={styles.scrollContent}
          showsVerticalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
        >
          <TouchableOpacity style={styles.backButton} onPress={onBack}>
            <Feather name="chevron-left" size={18} color={textColor} />
            <Text style={styles.backButtonText}>Retour</Text>
          </TouchableOpacity>

          <Text style={styles.title}>Ajouter un produit</Text>
          <Text style={styles.subtitle}>Choisissez comment l&apos;ajouter à votre frigo</Text>

          <TouchableOpacity style={styles.optionCard} onPress={() => setScannerOpen(true)}>
            <View style={styles.optionIconBox}>
              <Text style={styles.optionEmoji}>🧾</Text>
            </View>
            <View style={styles.optionTextCol}>
              <Text style={styles.optionTitle}>Scanner un ticket</Text>
              <Text style={styles.optionDesc}>Ajoutez toutes vos courses d&apos;un coup</Text>
            </View>
          </TouchableOpacity>

          <Text style={styles.sectionHeader}>OU SAISIR LES DÉTAILS</Text>

          <Text style={styles.fieldLabel}>Nom du produit</Text>
          <TextInput
            style={styles.input}
            placeholder="ex. Yaourt grec"
            placeholderTextColor="#9AA59F"
            value={name}
            onChangeText={setName}
          />

          <Text style={styles.fieldLabel}>Quantité</Text>
          <TextInput
            style={styles.input}
            placeholder="1"
            placeholderTextColor="#9AA59F"
            keyboardType="numeric"
            value={quantityText}
            onChangeText={setQuantityText}
          />

          <Text style={styles.fieldLabel}>Date de péremption</Text>
          <View style={styles.chipsRow}>
            {QUICK_DAYS.map((opt) => {
              const active = selectedQuickDays === opt.days;
              return (
                <TouchableOpacity
                  key={opt.days}
                  style={[styles.chip, active && styles.chipActive]}
                  onPress={() => handleSelectQuickDays(opt.days)}
                >
                  <Text style={[styles.chipText, active && styles.chipTextActive]}>
                    {opt.label}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>

          <View style={styles.dateRow}>
            <TextInput
              style={styles.dateInput}
              placeholder="JJ/MM/AAAA ou nb de jours"
              placeholderTextColor="#9AA59F"
              value={expiryText}
              onChangeText={handleExpiryChange}
            />
            <TouchableOpacity onPress={onScanDate} hitSlop={8}>
              <Text style={styles.scannerLink}>Scanner</Text>
            </TouchableOpacity>
          </View>
        </ScrollView>

        <View style={styles.footer}>
          <TouchableOpacity
            style={[styles.submitButton, (!name.trim() || submitting) && styles.submitDisabled]}
            onPress={handleSubmit}
            disabled={!name.trim() || submitting}
          >
            <Text style={styles.submitButtonText}>
              {submitting ? 'Ajout en cours...' : 'Ajouter au frigo'}
            </Text>
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor,
  },
  flexOne: {
    flex: 1,
  },
  scrollContent: {
    paddingHorizontal: 20,
    paddingTop: 12,
    paddingBottom: 20,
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
    marginBottom: 16,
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
    marginBottom: 18,
  },
  optionCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    padding: 14,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#E6EFEA',
  },
  optionIconBox: {
    width: 44,
    height: 44,
    borderRadius: 12,
    backgroundColor: '#E5F2EB',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 14,
  },
  optionEmoji: {
    fontSize: 20,
  },
  optionTextCol: {
    flex: 1,
  },
  optionTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: textColor,
  },
  optionDesc: {
    fontSize: 13,
    color: '#6B7972',
    marginTop: 2,
  },
  sectionHeader: {
    fontSize: 12,
    fontWeight: '700',
    color: '#6B7972',
    letterSpacing: 0.6,
    marginTop: 10,
    marginBottom: 14,
  },
  fieldLabel: {
    fontSize: 14,
    fontWeight: '700',
    color: textColor,
    marginBottom: 6,
  },
  input: {
    backgroundColor: '#FFFFFF',
    borderWidth: 1.5,
    borderColor: '#D6E2DC',
    borderRadius: 16,
    paddingHorizontal: 16,
    paddingVertical: 13,
    fontSize: 15,
    color: textColor,
    marginBottom: 14,
  },
  chipsRow: {
    flexDirection: 'row',
    gap: 8,
    marginBottom: 10,
  },
  chip: {
    paddingVertical: 7,
    paddingHorizontal: 12,
    borderRadius: 14,
    backgroundColor: '#FFFFFF',
    borderWidth: 1,
    borderColor: '#D6E2DC',
  },
  chipActive: {
    backgroundColor: '#E5F2EB',
    borderColor: primaryColor,
  },
  chipText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#5C6B64',
  },
  chipTextActive: {
    color: primaryColor,
    fontWeight: '700',
  },
  dateRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: '#FFFFFF',
    borderWidth: 1.5,
    borderColor: '#D6E2DC',
    borderRadius: 16,
    paddingHorizontal: 16,
    paddingVertical: 13,
    marginBottom: 8,
  },
  dateInput: {
    flex: 1,
    fontSize: 15,
    color: textColor,
    paddingVertical: 0,
    marginRight: 12,
  },
  scannerLink: {
    fontSize: 14,
    fontWeight: '700',
    color: primaryColor,
  },
  footer: {
    paddingHorizontal: 20,
    paddingVertical: 12,
    backgroundColor,
  },
  submitButton: {
    backgroundColor: primaryColor,
    borderRadius: 24,
    paddingVertical: 15,
    alignItems: 'center',
  },
  submitDisabled: {
    opacity: 0.5,
  },
  submitButtonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '700',
  },
});