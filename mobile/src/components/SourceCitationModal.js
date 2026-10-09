import React from 'react';
import { View, Text, StyleSheet, Modal, TouchableOpacity, ScrollView } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useTheme } from '../theme/ThemeContext';

export default function SourceCitationModal({ visible, source, onClose }) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();

  if (!source) return null;

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <TouchableOpacity
        style={[styles.overlay, { backgroundColor: theme.modalOverlay }]}
        activeOpacity={1}
        onPress={onClose}
      >
        <View
          style={[
            styles.sheet,
            {
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
              paddingBottom: Math.max(insets.bottom + 16, 32),
            },
          ]}
          onStartShouldSetResponder={() => true}
        >
          {/* Drag Handle */}
          <View style={[styles.dragHandle, { backgroundColor: theme.textMuted }]} />

          {/* Header */}
          <View style={styles.header}>
            <View style={styles.headerLeft}>
              <View style={[styles.iconBox, { backgroundColor: theme.primaryLight }]}>
                <Ionicons name="document-text" size={18} color={theme.primary} />
              </View>
              <View>
                <Text style={[styles.title, { color: theme.textPrimary }]}>{source.title}</Text>
                <Text style={[styles.subtitle, { color: theme.textSecondary }]}>
                  Page {source.page} · {source.docType}
                </Text>
              </View>
            </View>
            <TouchableOpacity onPress={onClose} style={styles.closeBtn}>
              <Ionicons name="close" size={22} color={theme.textSecondary} />
            </TouchableOpacity>
          </View>

          <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={styles.scrollBody}>
            {/* Section Tag */}
            <View style={[styles.sectionChip, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}>
              <Text style={[styles.sectionChipText, { color: theme.primary }]}>
                {source.section}
              </Text>
            </View>

            {/* Cited Passage Quote Box */}
            <View
              style={[
                styles.quoteBox,
                {
                  backgroundColor: theme.cardBgElevated,
                  borderColor: theme.cardBorder,
                  borderLeftColor: theme.primary,
                },
              ]}
            >
              <Ionicons
                name="quote"
                size={22}
                color={theme.primary}
                style={{ opacity: 0.5, marginBottom: 6 }}
              />
              <Text style={[styles.quoteText, { color: theme.textPrimary }]}>
                "{source.excerpt}"
              </Text>
            </View>

            {/* Document Metadata Details */}
            <View style={[styles.metaCard, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}>
              <Text style={[styles.metaHeader, { color: theme.textSecondary }]}>Official Source Details</Text>

              <View style={styles.metaRow}>
                <Text style={[styles.metaLabel, { color: theme.textMuted }]}>Issuing Authority:</Text>
                <Text style={[styles.metaValue, { color: theme.textPrimary }]}>{source.author}</Text>
              </View>

              <View style={styles.metaRow}>
                <Text style={[styles.metaLabel, { color: theme.textMuted }]}>Publication Date:</Text>
                <Text style={[styles.metaValue, { color: theme.textPrimary }]}>{source.publishedDate}</Text>
              </View>

              <View style={styles.metaRow}>
                <Text style={[styles.metaLabel, { color: theme.textMuted }]}>Source Trust:</Text>
                <View style={styles.verifiedRow}>
                  <Ionicons name="shield-checkmark" size={13} color={theme.success} />
                  <Text style={[styles.verifiedText, { color: theme.success }]}>
                    Verified Energy &amp; Tariff Rule
                  </Text>
                </View>
              </View>
            </View>

            {/* Close Button */}
            <TouchableOpacity
              style={[styles.dismissBtn, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
              onPress={onClose}
              activeOpacity={0.8}
            >
              <Text style={[styles.dismissText, { color: theme.textPrimary }]}>Done</Text>
            </TouchableOpacity>
          </ScrollView>
        </View>
      </TouchableOpacity>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    justifyContent: 'flex-end',
  },
  sheet: {
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    borderTopWidth: 1,
    borderLeftWidth: 1,
    borderRightWidth: 1,
    maxHeight: '80%',
    paddingHorizontal: 20,
    paddingTop: 12,
    paddingBottom: 32,
  },
  dragHandle: {
    width: 38,
    height: 4,
    borderRadius: 2,
    alignSelf: 'center',
    marginBottom: 14,
    opacity: 0.5,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 16,
  },
  headerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  iconBox: {
    width: 38,
    height: 38,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
  },
  title: {
    fontSize: 17,
    fontWeight: '800',
  },
  subtitle: {
    fontSize: 12,
    marginTop: 2,
  },
  closeBtn: {
    padding: 6,
  },
  scrollBody: {
    gap: 14,
  },
  sectionChip: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 8,
    borderWidth: 1,
  },
  sectionChipText: {
    fontSize: 12,
    fontWeight: '700',
  },
  quoteBox: {
    borderRadius: 12,
    borderWidth: 1,
    borderLeftWidth: 4,
    padding: 16,
  },
  quoteText: {
    fontSize: 14,
    lineHeight: 22,
    fontStyle: 'italic',
  },
  metaCard: {
    borderRadius: 12,
    borderWidth: 1,
    padding: 14,
    gap: 8,
  },
  metaHeader: {
    fontSize: 11,
    fontWeight: '700',
    textTransform: 'uppercase',
    letterSpacing: 0.4,
    marginBottom: 4,
  },
  metaRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  metaLabel: {
    fontSize: 12,
  },
  metaValue: {
    fontSize: 12,
    fontWeight: '600',
  },
  verifiedRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  verifiedText: {
    fontSize: 11,
    fontWeight: '700',
  },
  dismissBtn: {
    paddingVertical: 12,
    borderRadius: 12,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 6,
  },
  dismissText: {
    fontSize: 14,
    fontWeight: '600',
  },
});
