import React from 'react';
import { View, Text, StyleSheet, TouchableOpacity } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';

export default function SystemBanners({ onRefresh }) {
  const { theme, isStale, isOffline } = useTheme();

  if (!isStale && !isOffline) return null;

  return (
    <View style={styles.container}>
      {isOffline && (
        <View
          style={[
            styles.banner,
            { backgroundColor: theme.dangerBg, borderColor: theme.dangerBorder },
          ]}
        >
          <Ionicons name="cloud-offline" size={16} color={theme.danger} />
          <Text style={[styles.bannerText, { color: theme.textPrimary }]}>
            <Text style={{ fontWeight: '700', color: theme.danger }}>Offline: </Text>
            Network disconnected. Showing local telemetry cache.
          </Text>
          {onRefresh && (
            <TouchableOpacity onPress={onRefresh} style={styles.retryButton}>
              <Text style={[styles.retryText, { color: theme.danger }]}>Retry</Text>
            </TouchableOpacity>
          )}
        </View>
      )}

      {isStale && !isOffline && (
        <View
          style={[
            styles.banner,
            { backgroundColor: theme.warningBg, borderColor: theme.warningBorder },
          ]}
        >
          <Ionicons name="alert-circle" size={16} color={theme.warning} />
          <Text style={[styles.bannerText, { color: theme.textPrimary }]}>
            <Text style={{ fontWeight: '700', color: theme.warning }}>Stale data: </Text>
            Telemetry delayed by &gt;15 min. Syncing with grid node...
          </Text>
          {onRefresh && (
            <TouchableOpacity onPress={onRefresh} style={styles.retryButton}>
              <Text style={[styles.retryText, { color: theme.warning }]}>Sync</Text>
            </TouchableOpacity>
          )}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    paddingHorizontal: 16,
    paddingTop: 8,
    gap: 8,
  },
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 9,
    paddingHorizontal: 12,
    borderRadius: 10,
    borderWidth: 1,
    gap: 8,
  },
  bannerText: {
    flex: 1,
    fontSize: 12,
    lineHeight: 16,
  },
  retryButton: {
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  retryText: {
    fontSize: 12,
    fontWeight: '700',
  },
});
