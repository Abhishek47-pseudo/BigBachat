import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';

export default function MetricCard({
  title,
  value,
  unit = 'kWh',
  subText,
  subIcon,
  subColor,
  deviation,
  deviationType = 'warning', // 'danger' | 'warning' | 'success'
  style,
}) {
  const { theme } = useTheme();

  const getDeviationColor = () => {
    if (deviationType === 'danger') return theme.danger;
    if (deviationType === 'warning') return theme.warning;
    return theme.success;
  };

  const getDeviationBg = () => {
    if (deviationType === 'danger') return theme.dangerBg;
    if (deviationType === 'warning') return theme.warningBg;
    return theme.successBg;
  };

  return (
    <View
      style={[
        styles.card,
        {
          backgroundColor: theme.cardBg,
          borderColor: theme.cardBorder,
        },
        style,
      ]}
    >
      <Text style={[styles.title, { color: theme.textSecondary }]}>{title}</Text>

      <View style={styles.valueRow}>
        <Text style={[styles.value, { color: theme.textPrimary }]}>
          {typeof value === 'number' ? value.toLocaleString() : value}
        </Text>
        {unit ? <Text style={[styles.unit, { color: theme.textMuted }]}>{unit}</Text> : null}
      </View>

      {/* Deviation Indicator (e.g. +8.3% vs expected) */}
      {deviation ? (
        <View style={[styles.deviationBadge, { backgroundColor: getDeviationBg() }]}>
          <Ionicons
            name={deviation.startsWith('+') ? 'arrow-up' : 'arrow-down'}
            size={12}
            color={getDeviationColor()}
          />
          <Text style={[styles.deviationText, { color: getDeviationColor() }]}>
            {deviation}
          </Text>
        </View>
      ) : null}

      {/* Secondary metadata text */}
      {subText ? (
        <View style={styles.subTextRow}>
          {subIcon && (
            <Ionicons
              name={subIcon}
              size={12}
              color={subColor || theme.textMuted}
              style={{ marginRight: 4 }}
            />
          )}
          <Text
            style={[
              styles.subText,
              { color: subColor || theme.textSecondary },
            ]}
          >
            {subText}
          </Text>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: 14,
    borderWidth: 1,
    padding: 14,
    justifyContent: 'space-between',
    minHeight: 104,
  },
  title: {
    fontSize: 12,
    fontWeight: '600',
    letterSpacing: 0.2,
    marginBottom: 4,
  },
  valueRow: {
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 4,
    marginVertical: 2,
  },
  value: {
    fontSize: 22,
    fontWeight: '800',
    fontFamily: 'monospace',
    letterSpacing: -0.5,
  },
  unit: {
    fontSize: 12,
    fontWeight: '700',
  },
  deviationBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 6,
    marginTop: 4,
    gap: 3,
  },
  deviationText: {
    fontSize: 11,
    fontWeight: '700',
    fontFamily: 'monospace',
  },
  subTextRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 4,
  },
  subText: {
    fontSize: 11,
    fontWeight: '500',
  },
});
