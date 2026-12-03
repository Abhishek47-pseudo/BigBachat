import React, { useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, Modal } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';

export default function Header({
  title = 'BigBachat',
  subtitle,
  showStatus = true,
  lastUpdated = 'Updated 2 min ago',
  onOpenProfile,
}) {
  const {
    theme,
    isDark,
    toggleTheme,
    isStale,
    setIsStale,
    isOffline,
    setIsOffline,
    isLoadingSkeleton,
    setIsLoadingSkeleton,
  } = useTheme();

  const [settingsOpen, setSettingsOpen] = useState(false);

  // Status color logic: Offline = Red, Stale = Amber, Live = Green
  const statusColor = isOffline
    ? theme.danger
    : isStale
    ? theme.warning
    : theme.success;

  const statusLabel = isOffline ? 'Offline' : isStale ? 'Stale' : 'Live';

  return (
    <View style={[styles.container, { backgroundColor: theme.headerBg, borderBottomColor: theme.headerBorder }]}>
      <View style={styles.leftRow}>
        <View style={styles.titleContainer}>
          <View style={styles.logoRow}>
            <View style={[styles.boltIconContainer, { backgroundColor: theme.primaryLight }]}>
              <Ionicons name="flash" size={16} color={theme.primary} />
            </View>
            <Text style={[styles.brandTitle, { color: theme.textPrimary }]}>{title}</Text>
          </View>
          {subtitle ? (
            <Text style={[styles.subtitle, { color: theme.textSecondary }]}>{subtitle}</Text>
          ) : (
            <View style={styles.metaRow}>
              {showStatus && (
                <View style={styles.statusIndicator}>
                  <View style={[styles.statusDot, { backgroundColor: statusColor }]} />
                  <Text style={[styles.statusText, { color: statusColor }]}>{statusLabel}</Text>
                </View>
              )}
              <Text style={[styles.metaDivider, { color: theme.textMuted }]}>•</Text>
              <Text style={[styles.lastUpdatedText, { color: theme.textSecondary }]}>{lastUpdated}</Text>
            </View>
          )}
        </View>
      </View>

      <View style={styles.rightActions}>
        {/* Profile & Household Settings */}
        {onOpenProfile && (
          <TouchableOpacity
            onPress={onOpenProfile}
            style={[styles.iconButton, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
            accessibilityLabel="Profile and Household Settings"
          >
            <Ionicons name="person-circle-outline" size={19} color={theme.primary} />
          </TouchableOpacity>
        )}

        {/* Quick Theme Toggle */}
        <TouchableOpacity
          onPress={toggleTheme}
          style={[styles.iconButton, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
          accessibilityLabel="Toggle Light and Dark Mode"
        >
          <Ionicons
            name={isDark ? 'sunny-outline' : 'moon-outline'}
            size={18}
            color={theme.textPrimary}
          />
        </TouchableOpacity>

        {/* Demo State Control (Simulator for Stale, Offline, Skeletons) */}
        <TouchableOpacity
          onPress={() => setSettingsOpen(true)}
          style={[styles.iconButton, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
          accessibilityLabel="Developer State Controls"
        >
          <Ionicons name="options-outline" size={18} color={theme.textPrimary} />
        </TouchableOpacity>
      </View>

      {/* State Controls Modal */}
      <Modal
        visible={settingsOpen}
        transparent={true}
        animationType="fade"
        onRequestClose={() => setSettingsOpen(false)}
      >
        <TouchableOpacity
          style={[styles.modalOverlay, { backgroundColor: theme.modalOverlay }]}
          activeOpacity={1}
          onPress={() => setSettingsOpen(false)}
        >
          <View
            style={[styles.modalCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}
            onStartShouldSetResponder={() => true}
          >
            <View style={styles.modalHeader}>
              <Text style={[styles.modalTitle, { color: theme.textPrimary }]}>Simulation Controls</Text>
              <TouchableOpacity onPress={() => setSettingsOpen(false)}>
                <Ionicons name="close" size={20} color={theme.textSecondary} />
              </TouchableOpacity>
            </View>
            <Text style={[styles.modalSubtitle, { color: theme.textMuted }]}>
              Test UI resilience against operational states
            </Text>

            {/* Toggle Theme Option */}
            <TouchableOpacity
              style={[styles.toggleRow, { borderBottomColor: theme.cardBorder }]}
              onPress={toggleTheme}
            >
              <View style={styles.toggleLabelRow}>
                <Ionicons name={isDark ? 'moon' : 'sunny'} size={18} color={theme.accent} />
                <Text style={[styles.toggleText, { color: theme.textPrimary }]}>
                  {isDark ? 'Dark Theme (Active)' : 'Light Theme (Active)'}
                </Text>
              </View>
              <View style={[styles.toggleBadge, { backgroundColor: theme.cardHover }]}>
                <Text style={[styles.badgeText, { color: theme.textSecondary }]}>Switch</Text>
              </View>
            </TouchableOpacity>

            {/* Toggle Stale Data Option */}
            <TouchableOpacity
              style={[styles.toggleRow, { borderBottomColor: theme.cardBorder }]}
              onPress={() => setIsStale(!isStale)}
            >
              <View style={styles.toggleLabelRow}>
                <Ionicons name="time-outline" size={18} color={theme.warning} />
                <Text style={[styles.toggleText, { color: theme.textPrimary }]}>Stale Data Banner</Text>
              </View>
              <View
                style={[
                  styles.togglePill,
                  { backgroundColor: isStale ? theme.warning : theme.cardHover },
                ]}
              >
                <Text style={[styles.pillText, { color: isStale ? '#FFFFFF' : theme.textMuted }]}>
                  {isStale ? 'ON' : 'OFF'}
                </Text>
              </View>
            </TouchableOpacity>

            {/* Toggle Offline Mode Option */}
            <TouchableOpacity
              style={[styles.toggleRow, { borderBottomColor: theme.cardBorder }]}
              onPress={() => setIsOffline(!isOffline)}
            >
              <View style={styles.toggleLabelRow}>
                <Ionicons name="cloud-offline-outline" size={18} color={theme.danger} />
                <Text style={[styles.toggleText, { color: theme.textPrimary }]}>Offline Banner</Text>
              </View>
              <View
                style={[
                  styles.togglePill,
                  { backgroundColor: isOffline ? theme.danger : theme.cardHover },
                ]}
              >
                <Text style={[styles.pillText, { color: isOffline ? '#FFFFFF' : theme.textMuted }]}>
                  {isOffline ? 'ON' : 'OFF'}
                </Text>
              </View>
            </TouchableOpacity>

            {/* Toggle Skeleton Loaders */}
            <TouchableOpacity
              style={styles.toggleRow}
              onPress={() => setIsLoadingSkeleton(!isLoadingSkeleton)}
            >
              <View style={styles.toggleLabelRow}>
                <Ionicons name="hourglass-outline" size={18} color={theme.primary} />
                <Text style={[styles.toggleText, { color: theme.textPrimary }]}>Loading Skeleton</Text>
              </View>
              <View
                style={[
                  styles.togglePill,
                  { backgroundColor: isLoadingSkeleton ? theme.primary : theme.cardHover },
                ]}
              >
                <Text
                  style={[
                    styles.pillText,
                    { color: isLoadingSkeleton ? '#FFFFFF' : theme.textMuted },
                  ]}
                >
                  {isLoadingSkeleton ? 'ON' : 'OFF'}
                </Text>
              </View>
            </TouchableOpacity>
          </View>
        </TouchableOpacity>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    paddingHorizontal: 20,
    paddingTop: 12,
    paddingBottom: 14,
    borderBottomWidth: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  leftRow: {
    flex: 1,
  },
  titleContainer: {
    justifyContent: 'center',
  },
  logoRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  boltIconContainer: {
    width: 26,
    height: 26,
    borderRadius: 7,
    alignItems: 'center',
    justifyContent: 'center',
  },
  brandTitle: {
    fontSize: 20,
    fontWeight: '800',
    letterSpacing: -0.3,
  },
  subtitle: {
    fontSize: 13,
    marginTop: 2,
    fontWeight: '500',
  },
  metaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 4,
    gap: 6,
  },
  statusIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
  },
  statusDot: {
    width: 7,
    height: 7,
    borderRadius: 4,
  },
  statusText: {
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
    letterSpacing: 0.4,
  },
  metaDivider: {
    fontSize: 12,
  },
  lastUpdatedText: {
    fontSize: 12,
    fontWeight: '400',
  },
  rightActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  iconButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  modalOverlay: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
  },
  modalCard: {
    width: '100%',
    maxWidth: 340,
    borderRadius: 18,
    borderWidth: 1,
    padding: 20,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.3,
    shadowRadius: 20,
    elevation: 8,
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  modalTitle: {
    fontSize: 17,
    fontWeight: '700',
  },
  modalSubtitle: {
    fontSize: 13,
    marginTop: 4,
    marginBottom: 16,
  },
  toggleRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 12,
    borderBottomWidth: 1,
  },
  toggleLabelRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  toggleText: {
    fontSize: 14,
    fontWeight: '500',
  },
  togglePill: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 12,
    minWidth: 46,
    alignItems: 'center',
  },
  pillText: {
    fontSize: 12,
    fontWeight: '700',
  },
  toggleBadge: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 8,
  },
  badgeText: {
    fontSize: 12,
    fontWeight: '600',
  },
});
