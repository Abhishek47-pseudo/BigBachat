import React from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { useTheme } from '../theme/ThemeContext';

const STATE_COLORS = {
  HEALTHY: '#10B981',
  DEGRADED: '#F59E0B',
  STALE: '#F59E0B',
  UNAVAILABLE: '#EF4444',
};

export default function IntegrationsHealthCard({ health, notifications = [], onAcknowledge, onRefresh }) {
  const { theme } = useTheme();
  const integrations = health?.integrations || [];
  const overall = health?.overall_state || 'UNAVAILABLE';

  return (
    <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
      <View style={styles.headerRow}>
        <View>
          <Text style={[styles.title, { color: theme.textPrimary }]}>External Integrations</Text>
          <Text style={[styles.subtitle, { color: theme.textMuted }]}>Tariff, Weather & Telemetry Gateway</Text>
        </View>
        <View style={[styles.badge, { borderColor: STATE_COLORS[overall] || '#94A3B8' }]}>
          <Text style={[styles.badgeText, { color: STATE_COLORS[overall] || '#94A3B8' }]}>
            {overall}
          </Text>
        </View>
      </View>

      {integrations.map((item) => {
        const color = STATE_COLORS[item.state] || '#94A3B8';
        return (
          <View key={item.integration_id} style={[styles.row, { borderTopColor: theme.cardBorder }]}>
            <View style={{ flex: 1 }}>
              <Text style={[styles.itemName, { color: theme.textPrimary }]}>{item.name}</Text>
              <Text style={[styles.itemMeta, { color: theme.textMuted }]}>
                {item.category.toUpperCase()} · Refresh {item.refresh_interval_minutes}m · {item.freshness_status}
              </Text>
            </View>
            <Text style={[styles.stateText, { color }]}>{item.state}</Text>
          </View>
        );
      })}

      {notifications.length > 0 && (
        <View style={[styles.notifSection, { borderTopColor: theme.cardBorder }]}>
          <Text style={[styles.notifHeader, { color: theme.warning }]}>Active Alerts ({notifications.length})</Text>
          {notifications.slice(0, 3).map((n) => (
            <View key={n.notification_id} style={[styles.notifRow, { backgroundColor: theme.cardHover }]}>
              <View style={{ flex: 1 }}>
                <Text style={[styles.notifTitle, { color: theme.textPrimary }]}>{n.title}</Text>
                <Text style={[styles.notifMsg, { color: theme.textSecondary }]}>{n.message}</Text>
              </View>
              {!n.acknowledged && onAcknowledge && (
                <TouchableOpacity
                  style={styles.ackBtn}
                  onPress={() => onAcknowledge(n.notification_id)}
                >
                  <Text style={styles.ackText}>Ack</Text>
                </TouchableOpacity>
              )}
            </View>
          ))}
        </View>
      )}

      {onRefresh && (
        <TouchableOpacity style={[styles.refreshBtn, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]} onPress={onRefresh}>
          <Text style={[styles.refreshText, { color: theme.accent }]}>Refresh Integration Status</Text>
        </TouchableOpacity>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#111827',
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: '#1F2937',
    marginVertical: 8,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 10,
  },
  title: {
    color: '#F9FAFB',
    fontSize: 15,
    fontWeight: '700',
  },
  subtitle: {
    color: '#9CA3AF',
    fontSize: 12,
  },
  badge: {
    borderWidth: 1,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 3,
  },
  badgeText: {
    fontSize: 11,
    fontWeight: '700',
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 6,
    borderTopWidth: 1,
    borderTopColor: '#1F2937',
  },
  itemName: {
    color: '#E5E7EB',
    fontSize: 13,
    fontWeight: '600',
  },
  itemMeta: {
    color: '#9CA3AF',
    fontSize: 11,
  },
  stateText: {
    fontSize: 12,
    fontWeight: '700',
  },
  notifSection: {
    marginTop: 10,
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: '#1F2937',
  },
  notifHeader: {
    color: '#FBBF24',
    fontSize: 12,
    fontWeight: '700',
    marginBottom: 6,
  },
  notifRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 6,
  },
  notifTitle: {
    color: '#F9FAFB',
    fontSize: 12,
    fontWeight: '600',
  },
  notifMsg: {
    color: '#D1D5DB',
    fontSize: 11,
  },
  ackBtn: {
    backgroundColor: '#1F2937',
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 6,
    marginLeft: 8,
  },
  ackText: {
    color: '#60A5FA',
    fontSize: 11,
    fontWeight: '600',
  },
  refreshBtn: {
    marginTop: 10,
    alignItems: 'center',
    paddingVertical: 8,
    borderRadius: 8,
    backgroundColor: '#1F2937',
  },
  refreshText: {
    color: '#93C5FD',
    fontSize: 12,
    fontWeight: '600',
  },
});
