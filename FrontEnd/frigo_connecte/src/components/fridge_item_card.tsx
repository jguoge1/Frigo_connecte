import React from 'react';
import { StyleSheet, Text, TouchableOpacity } from 'react-native';
import { Colors } from '../constants/theme';
import { FridgeItem } from '../hooks/useFridge';

interface FridgeItemCardProps {
  item: FridgeItem;
  isExpiring: boolean;
  onPress: (item: FridgeItem) => void;
  /** Card width in px, computed by the grid so that 4 cards always fit one row. */
  width: number;
}

export function FridgeItemCard({ item, isExpiring, onPress, width }: FridgeItemCardProps) {
  const subtitle =
    item.days_left <= 0
      ? 'Today'
      : item.days_left === 1
      ? 'Tomorrow'
      : `${item.days_left} days`;

  return (
    <TouchableOpacity
      activeOpacity={0.85}
      style={[
        styles.card,
        { width, backgroundColor: isExpiring ? Colors.cardExpiring : Colors.cardFresh },
      ]}
      onPress={() => onPress(item)}
    >
      <Text style={styles.cardEmoji}>{item.icon}</Text>
      <Text style={styles.cardTitle} numberOfLines={2}>
        {item.name}
      </Text>
      <Text style={styles.cardSubtitle}>{subtitle}</Text>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  card: {
    aspectRatio: 1,
    borderRadius: 14,
    padding: 6,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardEmoji: {
    fontSize: 26,
    marginBottom: 4,
  },
  cardTitle: {
    color: Colors.white,
    fontWeight: '700',
    fontSize: 11,
    textAlign: 'center',
    lineHeight: 13,
  },
  cardSubtitle: {
    color: 'rgba(255, 255, 255, 0.85)',
    fontSize: 10,
    marginTop: 2,
    fontWeight: '500',
  },
});