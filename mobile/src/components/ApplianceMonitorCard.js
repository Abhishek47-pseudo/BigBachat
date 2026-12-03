import React, { useEffect, useState, useCallback, useMemo } from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ActivityIndicator,
  ScrollView,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import { getAppliancesState } from '../services/api';

const CATEGORIES = [
  { id: 'all', label: 'All' },
  { id: 'cooling', label: 'Cooling' },
  { id: 'lighting', label: 'Lights' },
  { id: 'kitchen', label: 'Kitchen' },
  { id: 'heavy', label: 'Heavy' },
  { id: 'electronics', label: 'Tech' },
  { id: 'laundry', label: 'Laundry' },
];

export default function ApplianceMonitorCard({
  householdId = 'HH-001',
  meterId = 'MTR-001',
  refreshKey = 0,
  onOpenDeveloperMode,
}) {
  const { theme } = useTheme();
  const [loading, setLoading] = useState(true);
  const [stateData, setStateData] = useState(null);
  const [selectedCategory, setSelectedCategory] = useState('all');

  const loadStates = useCallback(async () => {
    try {
      const res = await getAppliancesState(householdId, meterId, 'normal');
      setStateData(res);
    } catch (err) {
      console.warn('[ApplianceMonitorCard] failed:', err);
    } finally {
      setLoading(false);
    }
  }, [householdId, meterId]);

  useEffect(() => {
    loadStates();
  }, [loadStates, refreshKey]);

  const appliances = stateData?.appliances || [];
  const filteredAppliances = useMemo(() => {
    if (selectedCategory === 'all') return appliances;
    return appliances.filter(a => (a.category || 'general') === selectedCategory);
  }, [appliances, selectedCategory]);

  const activeAppliancesCount = useMemo(
    () => appliances.filter(a => a.state === 'ON').length,
    [appliances]
  );
  const hasUncertain = appliances.some(a => a.is_uncertain || a.state === 'UNCERTAIN');

  return (
    <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
      {/* Header */}
      <View style={styles.headerRow}>
        <View style={{ flex: 1 }}>
          <View style={styles.titleRow}>
            <Ionicons name="hardware-chip-outline" size={16} color={theme.primary} />
            <Text style={[styles.title, { color: theme.textPrimary }]}>
              Live Appliance Grid
            </Text>
            <View style={[styles.mlBadge, { backgroundColor: theme.primaryLight }]}>
              <Text style={[styles.mlBadgeText, { color: theme.primary }]}>ML NILM</Text>
            </View>
          </View>
          <Text style={[styles.subtitle, { color: theme.textMuted }]}>
            {stateData?.aggregate_kw != null
              ? `${stateData.aggregate_kw.toFixed(2)} kW · ${activeAppliancesCount}/${appliances.length} active · Auto-inferred from reading`
              : 'Automatic ML NILM & Smart-Plug Detection'}
          </Text>
        </View>

        {onOpenDeveloperMode && (
          <TouchableOpacity
            onPress={onOpenDeveloperMode}
            style={[styles.devBtn, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
            activeOpacity={0.75}
          >
            <Ionicons name="construct-outline" size={13} color={theme.primary} />
            <Text style={[styles.devBtnText, { color: theme.primary }]}>Dev Mode</Text>
          </TouchableOpacity>
        )}
      </View>

      {/* Legend + Category Filter Chips */}
      <View style={styles.legendRow}>
        <View style={styles.legendItem}>
          <View style={[styles.legendDot, { backgroundColor: theme.success }]} />
          <Text style={[styles.legendText, { color: theme.textSecondary }]}>ON (Green)</Text>
        </View>
        <View style={styles.legendItem}>
          <View style={[styles.legendDot, { backgroundColor: 'transparent', borderWidth: 1, borderColor: theme.cardBorder }]} />
          <Text style={[styles.legendText, { color: theme.textSecondary }]}>OFF (Blank)</Text>
        </View>
        {stateData?.unexplained_kw > 0.15 ? (
          <Text style={[styles.residualText, { color: theme.warning }]}>
            Residual: {Number(stateData.unexplained_kw).toFixed(2)} kW
          </Text>
        ) : null}
      </View>

      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={styles.filterRow}
      >
        {CATEGORIES.map(cat => {
          const active = selectedCategory === cat.id;
          return (
            <TouchableOpacity
              key={cat.id}
              onPress={() => setSelectedCategory(cat.id)}
              style={[
                styles.filterChip,
                {
                  backgroundColor: active ? theme.primaryLight : 'transparent',
                  borderColor: active ? theme.primary : theme.cardBorder,
                },
              ]}
            >
              <Text style={[styles.filterText, { color: active ? theme.primary : theme.textSecondary }]}>
                {cat.label}
              </Text>
            </TouchableOpacity>
          );
        })}
      </ScrollView>

      {hasUncertain && (
        <View style={[styles.uncertainBanner, { backgroundColor: theme.warningBg, borderColor: theme.warningBorder }]}>
          <Ionicons name="help-circle-outline" size={15} color={theme.warning} />
          <Text style={[styles.uncertainText, { color: theme.warning }]}>
            Some appliances show uncertain states due to ambiguous load residual. Smart-plugs resolve uncertainty.
          </Text>
        </View>
      )}

      {loading && appliances.length === 0 ? (
        <View style={styles.loadingBox}>
          <ActivityIndicator size="small" color={theme.primary} />
        </View>
      ) : (
        <View style={styles.grid}>
          {filteredAppliances.map(app => {
            const isOn = app.state === 'ON';
            const isUncertain = app.state === 'UNCERTAIN';
            const isObserved = app.data_source === 'observed';
            const qty = app.quantity || 1;
            const activeCnt = app.active_count != null ? app.active_count : (isOn ? 1 : 0);
            const confPct = Math.round((app.confidence || 0) * 100);

            // ON -> Green; OFF -> Blank / Colorless; UNCERTAIN -> subtle Amber
            const cellBg = isOn
              ? theme.successBg
              : isUncertain
              ? theme.warningBg
              : 'transparent';
            const cellBorder = isOn
              ? (theme.successBorder || theme.success)
              : isUncertain
              ? (theme.warningBorder || theme.warning)
              : theme.cardBorder;
            const iconBg = isOn
              ? theme.success
              : isUncertain
              ? theme.warning
              : theme.cardHover;
            const iconColor = isOn || isUncertain ? '#FFFFFF' : theme.textMuted;

            return (
              <View
                key={app.appliance_id}
                style={[
                  styles.cell,
                  {
                    backgroundColor: cellBg,
                    borderColor: cellBorder,
                    opacity: isOn || isUncertain ? 1 : 0.72,
                  },
                ]}
              >
                <View style={styles.cellTop}>
                  <View style={[styles.iconWrap, { backgroundColor: iconBg }]}>
                    <Ionicons name={app.icon || 'flash-outline'} size={15} color={iconColor} />
                  </View>
                  <View style={styles.cellBadges}>
                    <View
                      style={[
                        styles.statePill,
                        {
                          backgroundColor: isOn
                            ? theme.success
                            : isUncertain
                            ? theme.warning
                            : theme.cardHover,
                        },
                      ]}
                    >
                      <Text
                        style={[
                          styles.statePillText,
                          { color: isOn || isUncertain ? '#FFFFFF' : theme.textMuted },
                        ]}
                      >
                        {qty > 1 ? `${activeCnt}/${qty}` : app.state}
                      </Text>
                    </View>
                  </View>
                </View>

                <Text
                  style={[
                    styles.appName,
                    { color: isOn ? theme.textPrimary : theme.textSecondary },
                  ]}
                  numberOfLines={1}
                >
                  {app.name}
                </Text>

                <View style={styles.cellBottom}>
                  <Text
                    style={[
                      styles.kwText,
                      { color: isOn ? theme.success : theme.textMuted },
                    ]}
                  >
                    {Number(app.power_kw || 0).toFixed(2)} kW
                  </Text>
                  <Text style={[styles.sourceLabel, { color: isObserved ? theme.success : theme.textMuted }]}>
                    {isObserved ? 'Plug' : `ML ${confPct}%`}
                  </Text>
                </View>
              </View>
            );
          })}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: 14,
    borderWidth: 1,
    padding: 14,
    gap: 10,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 8,
  },
  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  title: {
    fontSize: 15,
    fontWeight: '700',
  },
  mlBadge: {
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 5,
  },
  mlBadgeText: {
    fontSize: 9,
    fontWeight: '800',
  },
  subtitle: {
    fontSize: 11,
    marginTop: 2,
  },
  devBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 8,
    borderWidth: 1,
  },
  devBtnText: {
    fontSize: 11,
    fontWeight: '700',
  },
  legendRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  legendItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
  },
  legendDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  legendText: {
    fontSize: 10,
    fontWeight: '600',
  },
  residualText: {
    marginLeft: 'auto',
    fontSize: 10,
    fontWeight: '700',
  },
  filterRow: {
    gap: 6,
    paddingVertical: 2,
  },
  filterChip: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 14,
    borderWidth: 1,
  },
  filterText: {
    fontSize: 11,
    fontWeight: '600',
  },
  uncertainBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    padding: 9,
    borderRadius: 10,
    borderWidth: 1,
  },
  uncertainText: {
    flex: 1,
    fontSize: 11,
    lineHeight: 15,
  },
  loadingBox: {
    paddingVertical: 18,
    alignItems: 'center',
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  cell: {
    width: '48.5%',
    borderRadius: 11,
    borderWidth: 1.2,
    padding: 10,
    gap: 6,
  },
  cellTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  iconWrap: {
    width: 28,
    height: 28,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cellBadges: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  statePill: {
    paddingHorizontal: 7,
    paddingVertical: 2,
    borderRadius: 6,
  },
  statePillText: {
    fontSize: 10,
    fontWeight: '800',
  },
  appName: {
    fontSize: 12,
    fontWeight: '700',
  },
  cellBottom: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  kwText: {
    fontSize: 11,
    fontWeight: '700',
  },
  sourceLabel: {
    fontSize: 10,
    fontWeight: '600',
  },
});
