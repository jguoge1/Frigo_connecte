import React, { useState } from 'react';
import {
  ScrollView,
  StatusBar,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Feather } from '@expo/vector-icons';
import { Colors } from '../constants/theme';
import { FridgeItem } from '../hooks/useFridge';


interface ItemDetailViewProps {
  item: FridgeItem;
  onBack: () => void;
  onSave: (newDays: number) => void;
  onDelete?: (itemId: string, discarded: boolean) => void;
}

export function ItemDetailView({
  item,
  onBack,
  onSave,
  onDelete,
}: ItemDetailViewProps) {
  const [daysValue, setDaysValue] = useState<number>(item.days_left);
  const [customDaysInput, setCustomDaysInput] = useState<string>(
    item.days_left > 3 ? item.days_left.toString() : ''
  );
  const [notificationsEnabled, setNotificationsEnabled] = useState<boolean>(true);

  const handleChipPress = (d: number) => {
    setDaysValue(d);
    setCustomDaysInput('');
  };

  const handleCustomInputChange = (text: string) => {
    setCustomDaysInput(text);
    const parsed = parseInt(text, 10);
    if (!isNaN(parsed)) {
      setDaysValue(parsed);
    }
  };

  const formatDaysLeft = (days: number): string => {
    if (days <= 0) return "Périme aujourd'hui";
    if (days === 1) return 'Périme demain';
    return `Périme dans ${days} jours`;
  };

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="dark-content" />
      <View style={styles.detailHeader}>
        <TouchableOpacity style={styles.backButton} onPress={onBack}>
          <Feather name="chevron-left" size={20} color={Colors.textPrimary} />
          <Text style={styles.backButtonText}>Retour</Text>
        </TouchableOpacity>
      </View>

      <ScrollView contentContainerStyle={styles.detailContent} showsVerticalScrollIndicator={false}>
        <Text style={styles.detailTitle}>{item.name}</Text>
        <Text style={styles.detailSubtitle}>{formatDaysLeft(daysValue)}</Text>

        <View style={styles.infoCard}>
          <Text style={styles.infoCardLabel}>Date de péremption</Text>
          <Text style={styles.infoCardValue}>
            {daysValue} jours restants · défini par l'application
          </Text>
        </View>

        <Text style={styles.sectionLabel}>AJUSTER LES JOURS</Text>

        <View style={styles.quickDaysContainer}>
          <Text style={styles.optionTitle}>Sélection rapide :</Text>
          <View style={styles.daysButtonsRow}>
            {[1, 2, 3, 7, 14].map((d) => (
              <TouchableOpacity
                key={d}
                style={[
                  styles.dayChip,
                  daysValue === d && !customDaysInput && styles.dayChipActive,
                ]}
                onPress={() => handleChipPress(d)}
              >
                <Text
                  style={[
                    styles.dayChipText,
                    daysValue === d && !customDaysInput && styles.dayChipTextActive,
                  ]}
                >
                  {d}j
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>

        <Text style={styles.sectionLabel}>OU SAISIR UN NOMBRE EXACT</Text>
        <View style={styles.actionOptionCard}>
          <View style={styles.optionIconBox}>
            <Feather name="edit-3" size={20} color={Colors.textPrimary} />
          </View>
          <View style={{ flex: 1 }}>
            <TextInput
              style={styles.customInput}
              keyboardType="numeric"
              value={customDaysInput}
              onChangeText={handleCustomInputChange}
              placeholder="Ex: 25 jours"
              placeholderTextColor="#9AA59F"
            />
          </View>
        </View>

        <Text style={styles.sectionLabel}>ALERTES</Text>

        <View style={styles.alertCard}>
          <View>
            <Text style={styles.optionTitle}>Me prévenir 2 jours avant</Text>
            <Text style={styles.optionSubtitle}>Notifications push</Text>
          </View>
          <Switch
            value={notificationsEnabled}
            onValueChange={setNotificationsEnabled}
            trackColor={{ false: '#C9D3CE', true: Colors.primary }}
            thumbColor={Colors.white}
          />
        </View>

        <TouchableOpacity style={styles.saveDateButton} onPress={() => onSave(daysValue)}>
          <Text style={styles.saveDateButtonText}>Enregistrer la date</Text>
        </TouchableOpacity>

        {onDelete && (
          <View style={styles.deleteActionsRow}>
            <TouchableOpacity
              style={[styles.secondaryActionButton, styles.consumeButton]}
              onPress={() => onDelete(item.id, false)}
            >
              <Text style={styles.saveDateButtonText}>Consommé</Text>
            </TouchableOpacity>

            <TouchableOpacity
              style={[styles.secondaryActionButton, styles.discardButton]}
              onPress={() => onDelete(item.id, true)}
            >
              <Text style={styles.saveDateButtonText}>Jeté</Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: Colors.background,
  },
  detailHeader: {
    paddingHorizontal: 18,
    paddingTop: 12,
  },
  backButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: Colors.white,
    paddingVertical: 8,
    paddingHorizontal: 14,
    borderRadius: 20,
    alignSelf: 'flex-start',
    borderWidth: 1,
    borderColor: Colors.border,
  },
  backButtonText: {
    fontSize: 14,
    fontWeight: '600',
    color: Colors.textPrimary,
    marginLeft: 4,
  },
  detailContent: {
    paddingHorizontal: 20,
    paddingBottom: 40,
    paddingTop: 10,
  },
  detailTitle: {
    fontSize: 28,
    fontWeight: '800',
    color: Colors.textPrimary,
  },
  detailSubtitle: {
    fontSize: 14,
    color: Colors.textSecondary,
    marginTop: 2,
    marginBottom: 20,
  },
  infoCard: {
    backgroundColor: Colors.white,
    borderRadius: 16,
    padding: 16,
    marginBottom: 24,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  infoCardLabel: {
    fontSize: 15,
    fontWeight: '700',
    color: Colors.textPrimary,
    marginBottom: 4,
  },
  infoCardValue: {
    fontSize: 13,
    color: Colors.textSecondary,
  },
  sectionLabel: {
    fontSize: 12,
    fontWeight: '700',
    color: Colors.textSecondary,
    marginBottom: 10,
    letterSpacing: 0.5,
  },
  quickDaysContainer: {
    backgroundColor: Colors.white,
    borderRadius: 16,
    padding: 14,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  daysButtonsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: 10,
  },
  dayChip: {
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: 10,
    backgroundColor: '#F0F4F1',
  },
  dayChipActive: {
    backgroundColor: Colors.primary,
  },
  dayChipText: {
    fontSize: 13,
    fontWeight: '600',
    color: Colors.textPrimary,
  },
  dayChipTextActive: {
    color: Colors.white,
  },
  actionOptionCard: {
    backgroundColor: Colors.white,
    borderRadius: 16,
    padding: 14,
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 16,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  optionIconBox: {
    width: 38,
    height: 38,
    borderRadius: 10,
    backgroundColor: '#F0F4F1',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
  },
  customInput: {
    fontSize: 16,
    fontWeight: '600',
    color: Colors.textPrimary,
    paddingVertical: 4,
  },
  optionTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: Colors.textPrimary,
  },
  optionSubtitle: {
    fontSize: 12,
    color: Colors.textSecondary,
    marginTop: 2,
  },
  alertCard: {
    backgroundColor: Colors.white,
    borderRadius: 16,
    padding: 14,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 24,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  saveDateButton: {
    backgroundColor: Colors.primary,
    borderRadius: 24,
    paddingVertical: 14,
    alignItems: 'center',
    marginBottom: 12,
  },
  saveDateButtonText: {
    color: Colors.white,
    fontSize: 15,
    fontWeight: '700',
  },
  deleteActionsRow: {
    flexDirection: 'row',
    gap: 10,
  },
  secondaryActionButton: {
    flex: 1,
    borderRadius: 24,
    paddingVertical: 13,
    alignItems: 'center',
  },
  consumeButton: {
    backgroundColor: Colors.cardFresh,
  },
  discardButton: {
    backgroundColor: Colors.cardExpiring,
  },
});