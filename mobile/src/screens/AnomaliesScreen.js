import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  RefreshControl,
  TouchableOpacity,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import Header from '../components/Header';
import FilterChips from '../components/FilterChips';
import AnomalyCard from '../components/AnomalyCard';
import AnomalyDetailModal from '../components/AnomalyDetailModal';
import { ANOMALIES_LIST } from '../data/mockData';

export default function AnomaliesScreen({ onExplainAnomaly }) {
  const { theme } = useTheme();
  const [anomalies, setAnomalies] = useState(ANOMALIES_LIST);
  const [dateRange, setDateRange] = useState('today');
  const [severityFilter, setSeverityFilter] = useState('all');
  const [refreshing, setRefreshing] = useState(false);
  const [selectedAnomaly, setSelectedAnomaly] = useState(null);

  const dateOptions = [
    { label: 'Today (20 Sep)', value: 'today' },
    { label: 'Last 7 Days', value: '7d' },
    { label: 'Last 30 Days', value: '30d' },
  ];

  const severityOptions = [
    { label: 'All Spikes', value: 'all', count: anomalies.length },
    { label: 'High Surge', value: 'High', colorDot: theme.danger, count: anomalies.filter(a => a.severity === 'High').length },
    { label: 'Medium', value: 'Medium', colorDot: theme.warning, count: anomalies.filter(a => a.severity === 'Medium').length },
    { label: 'Minor', value: 'Low', colorDot: theme.success, count: anomalies.filter(a => a.severity === 'Low').length },
  ];

  const onRefresh = () => {
    setRefreshing(true);
    setTimeout(() => setRefreshing(false), 800);
  };

  const handleToggleReviewed = id => {
    setAnomalies(prev =>
      prev.map(a => (a.id === id ? { ...a, reviewed: !a.reviewed } : a))
    );
    if (selectedAnomaly && selectedAnomaly.id === id) {
      setSelectedAnomaly(prev => ({ ...prev, reviewed: !prev.reviewed }));
    }
  };

  // Filter items
  const filteredList = anomalies.filter(item => {
    // Date filter
    if (dateRange === 'today' && item.date !== '20 Sep') return false;
    // Severity filter
    if (severityFilter !== 'all' && item.severity !== severityFilter) return false;
    return true;
  });

  return (
    <View style={[styles.container, { backgroundColor: theme.bg }]}>
      <Header title="Energy Spikes & Leaks" subtitle="Catch unusual power surges early to prevent high bills & waste" showStatus={false} />

      <ScrollView
        style={styles.scrollArea}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor={theme.primary}
            colors={[theme.primary]}
          />
        }
      >
        {/* Date Range Chips */}
        <View style={styles.filterSection}>
          <FilterChips
            options={dateOptions}
            selected={dateRange}
            onSelect={val => setDateRange(val)}
          />
        </View>

        {/* Severity Filter Chips */}
        <View style={styles.filterSection}>
          <FilterChips
            options={severityOptions}
            selected={severityFilter}
            onSelect={val => setSeverityFilter(val)}
          />
        </View>

        {/* Summary Strip */}
        <View
          style={[
            styles.summaryStrip,
            {
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
            },
          ]}
        >
          <View style={styles.summaryItem}>
            <Text style={[styles.summaryLabel, { color: theme.textMuted }]}>Spikes Spotted</Text>
            <Text style={[styles.summaryVal, { color: theme.danger }]}>
              {filteredList.length} Events
            </Text>
          </View>
          <View style={[styles.divider, { backgroundColor: theme.cardBorder }]} />
          <View style={styles.summaryItem}>
            <Text style={[styles.summaryLabel, { color: theme.textMuted }]}>Biggest Surge</Text>
            <Text style={[styles.summaryVal, { color: theme.warning }]}>+8.3%</Text>
          </View>
          <View style={[styles.divider, { backgroundColor: theme.cardBorder }]} />
          <View style={styles.summaryItem}>
            <Text style={[styles.summaryLabel, { color: theme.textMuted }]}>Highest Surge Day</Text>
            <Text style={[styles.summaryVal, { color: theme.textPrimary }]}>20 Sep</Text>
          </View>
        </View>

        {/* Anomalies List or Empty State */}
        {filteredList.length > 0 ? (
          <View style={styles.listContainer}>
            {filteredList.map(item => (
              <AnomalyCard
                key={item.id}
                item={item}
                onPress={selected => setSelectedAnomaly(selected)}
              />
            ))}
          </View>
        ) : (
          /* Empty State */
          <View
            style={[
              styles.emptyStateCard,
              {
                backgroundColor: theme.cardBg,
                borderColor: theme.cardBorder,
              },
            ]}
          >
            <View style={[styles.emptyIconCircle, { backgroundColor: theme.successBg }]}>
              <Ionicons name="checkmark-done-circle-outline" size={42} color={theme.success} />
            </View>
            <Text style={[styles.emptyTitle, { color: theme.textPrimary }]}>
              All Energy Use Normal &amp; Green
            </Text>
            <Text style={[styles.emptySubtitle, { color: theme.textSecondary }]}>
              No unusual power surges detected in this period. Electricity usage is operating efficiently on budget!
            </Text>
            <TouchableOpacity
              style={[styles.resetFilterBtn, { backgroundColor: theme.cardHover }]}
              onPress={() => {
                setDateRange('7d');
                setSeverityFilter('all');
              }}
            >
              <Text style={[styles.resetFilterText, { color: theme.accent }]}>
                Expand filter to 7 days
              </Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>

      {/* Anomaly Detail Bottom Sheet Modal */}
      <AnomalyDetailModal
        visible={!!selectedAnomaly}
        anomaly={selectedAnomaly}
        onClose={() => setSelectedAnomaly(null)}
        onExplainAnomaly={onExplainAnomaly}
        onToggleReviewed={handleToggleReviewed}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  scrollArea: {
    flex: 1,
  },
  scrollContent: {
    padding: 16,
    paddingBottom: 36,
    gap: 12,
  },
  filterSection: {
    marginBottom: 2,
  },
  summaryStrip: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    alignItems: 'center',
    paddingVertical: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  summaryItem: {
    alignItems: 'center',
  },
  summaryLabel: {
    fontSize: 10,
    fontWeight: '600',
    marginBottom: 2,
  },
  summaryVal: {
    fontSize: 13,
    fontWeight: '800',
    fontFamily: 'monospace',
  },
  divider: {
    width: 1,
    height: 24,
  },
  listContainer: {
    marginTop: 4,
  },
  emptyStateCard: {
    borderRadius: 16,
    borderWidth: 1,
    padding: 28,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 20,
    gap: 10,
  },
  emptyIconCircle: {
    width: 68,
    height: 68,
    borderRadius: 34,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 6,
  },
  emptyTitle: {
    fontSize: 16,
    fontWeight: '700',
    textAlign: 'center',
  },
  emptySubtitle: {
    fontSize: 13,
    textAlign: 'center',
    lineHeight: 18,
    paddingHorizontal: 12,
  },
  resetFilterBtn: {
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
    marginTop: 8,
  },
  resetFilterText: {
    fontSize: 12,
    fontWeight: '700',
  },
});
