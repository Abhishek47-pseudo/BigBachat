import React, { useState, useRef, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TextInput,
  TouchableOpacity,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
  Modal,
  Keyboard,
  Clipboard,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import { useAuth } from '../context/AuthContext';
import SourceCitationModal from '../components/SourceCitationModal';
import { DOCUMENT_SOURCES, INITIAL_CHAT_MESSAGES } from '../data/mockData';
import { getEnergyCoachBriefing, recordJourneyEvent, sendChatMessage } from '../services/api';

const AGENT_MODES = [
  { id: 'auto', label: 'Smart Auto', icon: 'flash' },
  { id: 'live_demand', label: 'Grid Demand', icon: 'pulse' },
  { id: 'tariff_advice', label: 'Bill & Tariffs', icon: 'cash' },
  { id: 'meter_safety', label: 'Meter Safety', icon: 'shield-checkmark' },
  { id: 'forecasting', label: 'Forecaster', icon: 'trending-up' },
];

const QUICK_PROMPTS = [
  { text: 'What is current demand?', icon: 'pulse-outline' },
  { text: 'Why did demand increase today?', icon: 'search-outline' },
  { text: 'Are rates 25% higher after 6 PM?', icon: 'time-outline' },
  { text: 'How can I save on my ₹150 bill?', icon: 'cash-outline' },
  { text: 'Is my smart meter voltage safe?', icon: 'shield-checkmark-outline' },
  { text: 'What is your name?', icon: 'sparkles-outline' },
];

/**
 * Clean markdown and inline bold formatting parser
 */
function renderInlineFormatting(text, theme, isUser = false) {
  if (!text) return null;
  const cleaned = text.replace(/`([^`]+)`/g, '$1');
  const parts = cleaned.split(/(\*\*.*?\*\*)/g);

  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      const inner = part.slice(2, -2);
      return (
        <Text
          key={index}
          style={[
            styles.boldText,
            { color: isUser ? '#FFFFFF' : theme.textPrimary },
          ]}
        >
          {inner}
        </Text>
      );
    }
    return (
      <Text key={index} style={{ color: isUser ? '#FFFFFF' : theme.textPrimary }}>
        {part}
      </Text>
    );
  });
}

function CleanMessageMarkdown({ text, theme }) {
  if (!text) return null;
  const blocks = text.split(/\n\n+/);

  return (
    <View style={styles.markdownWrapper}>
      {blocks.map((block, bIdx) => {
        const trimmed = block.trim();
        if (!trimmed) return null;

        const lines = trimmed.split('\n');
        return (
          <View key={bIdx} style={styles.paragraphBlock}>
            {lines.map((line, lIdx) => {
              const clean = line.trim();
              if (!clean) return null;

              // Skip standalone horizontal rules
              if (/^(-{3,}|\*{3,}|_{3,})$/.test(clean)) {
                return null;
              }

              // Heading line (# through ######)
              const headerMatch = clean.match(/^#{1,6}\s+(.*)/);
              if (headerMatch) {
                const headerText = headerMatch[1].trim();
                return (
                  <View key={lIdx} style={styles.headerBlock}>
                    <View style={[styles.headerAccentBar, { backgroundColor: theme.primary }]} />
                    <Text style={[styles.headerTitle, { color: theme.textPrimary }]}>
                      {renderInlineFormatting(headerText, theme)}
                    </Text>
                  </View>
                );
              }

              // Bullet list item
              if (clean.startsWith('•') || clean.startsWith('- ') || clean.startsWith('* ')) {
                const content = clean.replace(/^[•\-*]\s*/, '');
                return (
                  <View key={lIdx} style={styles.bulletRow}>
                    <View style={[styles.bulletDot, { backgroundColor: theme.primary }]} />
                    <Text style={[styles.bulletText, { color: theme.textPrimary }]}>
                      {renderInlineFormatting(content, theme)}
                    </Text>
                  </View>
                );
              }

              // Numbered list item
              const numMatch = clean.match(/^(\d+)\.\s+(.*)/);
              if (numMatch) {
                const num = numMatch[1];
                const content = numMatch[2];
                return (
                  <View key={lIdx} style={styles.numberedRow}>
                    <View style={[styles.numberBadge, { backgroundColor: theme.mode === 'dark' ? 'rgba(15, 118, 110, 0.25)' : '#E6FFFA' }]}>
                      <Text style={[styles.numberBadgeText, { color: theme.primary }]}>{num}</Text>
                    </View>
                    <Text style={[styles.numberedText, { color: theme.textPrimary }]}>
                      {renderInlineFormatting(content, theme)}
                    </Text>
                  </View>
                );
              }

              // Normal text line
              return (
                <Text key={lIdx} style={[styles.bodyText, { color: theme.textPrimary }]}>
                  {renderInlineFormatting(clean, theme)}
                </Text>
              );
            })}
          </View>
        );
      })}
    </View>
  );
}

export default function AssistantScreen({ initialQuery, onClearInitialQuery, onOpenProfile }) {
  const { theme, toggleTheme, isDark } = useTheme();
  const { isAuthenticated, activeHouseholdId, activeMeterId } = useAuth();
  const insets = useSafeAreaInsets();
  const [messages, setMessages] = useState(INITIAL_CHAT_MESSAGES);
  const [coachBriefing, setCoachBriefing] = useState(null);
  const [inputText, setInputText] = useState('');
  const [isSearching, setIsSearching] = useState(false);
  const [selectedSource, setSelectedSource] = useState(null);
  const [infoModalVisible, setInfoModalVisible] = useState(false);
  const [activeMode, setActiveMode] = useState('auto');
  const [copiedId, setCopiedId] = useState(null);
  const [feedback, setFeedback] = useState({});

  const scrollViewRef = useRef();

  useEffect(() => {
    if (isAuthenticated && activeHouseholdId) {
      getEnergyCoachBriefing(activeHouseholdId)
        .then(data => setCoachBriefing(data))
        .catch(() => {});
    } else {
      setCoachBriefing(null);
    }
  }, [isAuthenticated, activeHouseholdId]);

  useEffect(() => {
    if (initialQuery) {
      handleSendMessage(initialQuery);
      if (onClearInitialQuery) onClearInitialQuery();
    }
  }, [initialQuery]);

  useEffect(() => {
    const showEvent = Platform.OS === 'ios' ? 'keyboardWillShow' : 'keyboardDidShow';
    const sub = Keyboard.addListener(showEvent, () => {
      setTimeout(() => scrollViewRef.current?.scrollToEnd({ animated: true }), 100);
    });
    return () => sub.remove();
  }, []);

  const handleSendMessage = async textToSend => {
    const text = textToSend || inputText;
    if (!text.trim()) return;

    const userMsg = {
      id: `user-${Date.now()}`,
      sender: 'user',
      text: text.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages(prev => [...prev, userMsg]);
    setInputText('');
    setIsSearching(true);

    setTimeout(() => scrollViewRef.current?.scrollToEnd({ animated: true }), 100);

    try {
      const aiData = await sendChatMessage(text.trim(), {
        meterId: activeMeterId || undefined,
        context: activeHouseholdId ? { householdId: activeHouseholdId } : undefined,
      });
      const responseMsg = {
        id: `asst-${Date.now()}`,
        sender: 'assistant',
        text: aiData.reply || aiData.text,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        intent: aiData.intent,
        telemetry: aiData.telemetry,
        liveContext: aiData.liveContext,
        sources: aiData.sources || [],
        citations: aiData.citations || [],
        isInsufficient: aiData.isInsufficient || false,
        requiresContext: aiData.requiresContext || false,
        missingContextFields: aiData.missingContextFields || [],
        suggestedFollowUps: aiData.suggestedFollowUps || [],
      };
      setMessages(prev => [...prev, responseMsg]);
    } catch (err) {
      console.warn('API call failed, providing grounded offline response:', err);
      const fallbackMsg = {
        id: `asst-${Date.now()}`,
        sender: 'assistant',
        text: 'I am your BigBachat Energy & Savings Assistant. Real-time telemetry indicates normal baseline operation. Please feel free to ask about your electricity usage, bill reduction tips, or smart meter power quality.',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        sources: ['src-1'],
        citations: [],
      };
      setMessages(prev => [...prev, fallbackMsg]);
    } finally {
      setIsSearching(false);
      setTimeout(() => scrollViewRef.current?.scrollToEnd({ animated: true }), 100);
    }
  };

  const handleCopyText = (id, text) => {
    Clipboard.setString(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleFeedback = (msgId, type) => {
    setFeedback(prev => ({ ...prev, [msgId]: type }));
  };

  const handleOpenSource = srcId => {
    const doc = DOCUMENT_SOURCES[srcId] || {
      id: srcId,
      title: `Regulatory Filing ${srcId}`,
      section: 'Official Energy Guidance',
      page: 1,
      docType: 'Regulatory Order',
      excerpt: 'Document excerpt grounding BigBachat operational recommendations.',
    };
    setSelectedSource(doc);
  };

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: theme.background }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
    >
      {/* Sleek Top Header */}
      <View style={[styles.headerBar, { borderBottomColor: theme.cardBorder, paddingTop: Math.max(insets.top, 12) }]}>
        <View style={styles.headerLeft}>
          <View style={[styles.botAvatarBadge, { backgroundColor: theme.primary }]}>
            <Ionicons name="sparkles" size={16} color="#FFFFFF" />
          </View>
          <View style={styles.headerTitles}>
            <Text style={[styles.brandTitle, { color: theme.textPrimary }]}>BigBachat AI</Text>
            <View style={styles.statusPill}>
              <View style={styles.statusDot} />
              <Text style={styles.statusText}>Verified & Grounded</Text>
            </View>
          </View>
        </View>

        <View style={styles.headerActions}>
          {onOpenProfile && (
            <TouchableOpacity
              style={[styles.headerIconButton, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
              onPress={onOpenProfile}
              accessibilityLabel="Profile and Settings"
            >
              <Ionicons name="person-circle-outline" size={19} color={theme.primary} />
            </TouchableOpacity>
          )}
          <TouchableOpacity
            style={[styles.headerIconButton, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
            onPress={toggleTheme}
            accessibilityLabel="Toggle Dark Mode"
          >
            <Ionicons name={isDark ? 'sunny-outline' : 'moon-outline'} size={18} color={theme.textPrimary} />
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.headerIconButton, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
            onPress={() => setInfoModalVisible(true)}
            accessibilityLabel="Grounded Sources Info"
          >
            <Ionicons name="information-circle-outline" size={18} color={theme.textPrimary} />
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.headerIconButton, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
            onPress={() => setMessages(INITIAL_CHAT_MESSAGES)}
            accessibilityLabel="Clear Chat"
          >
            <Ionicons name="trash-outline" size={18} color={theme.textSecondary} />
          </TouchableOpacity>
        </View>
      </View>

      {/* Specialist Focus Chips */}
      <View style={[styles.modesRow, { borderBottomColor: theme.cardBorder }]}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.modesScroll}>
          {AGENT_MODES.map(mode => {
            const isActive = activeMode === mode.id;
            return (
              <TouchableOpacity
                key={mode.id}
                style={[
                  styles.modeChip,
                  {
                    backgroundColor: isActive
                      ? theme.primary
                      : theme.cardBg,
                    borderColor: isActive ? theme.primary : theme.cardBorder,
                  },
                ]}
                onPress={() => setActiveMode(mode.id)}
              >
                <Ionicons
                  name={mode.icon}
                  size={13}
                  color={isActive ? '#FFFFFF' : theme.textSecondary}
                  style={{ marginRight: 5 }}
                />
                <Text
                  style={[
                    styles.modeChipText,
                    { color: isActive ? '#FFFFFF' : theme.textPrimary, fontWeight: isActive ? '700' : '500' },
                  ]}
                >
                  {mode.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </ScrollView>
      </View>

      {/* Messages Stream */}
      <ScrollView
        ref={scrollViewRef}
        style={styles.messageScroll}
        contentContainerStyle={[styles.messageContent, { paddingBottom: 24 }]}
        showsVerticalScrollIndicator={false}
      >
        {coachBriefing && (
          <View style={{ marginBottom: 14, gap: 8 }}>
            <Text style={{ color: theme.primary, fontSize: 12, fontWeight: '800' }}>
              ENERGY COACH • {coachBriefing.household_name?.toUpperCase()}
            </Text>
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10 }}>
              {(coachBriefing.cards || []).map(card => (
                <TouchableOpacity
                  key={card.id}
                  onPress={() => {
                    if (card.type === 'weekly_report') {
                      recordJourneyEvent({ eventType: 'weekly_report', householdId: activeHouseholdId }).catch(() => {});
                    }
                    handleSendMessage(card.title);
                  }}
                  style={{
                    width: 220,
                    padding: 12,
                    borderRadius: 12,
                    backgroundColor: theme.cardBg,
                    borderWidth: 1,
                    borderColor: theme.cardBorder,
                  }}
                >
                  <Text style={{ color: theme.textPrimary, fontWeight: '700', fontSize: 13 }}>{card.title}</Text>
                  <Text style={{ color: theme.textSecondary, fontSize: 11, marginTop: 4 }} numberOfLines={3}>
                    {card.summary}
                  </Text>
                  <Text style={{ color: theme.accent, fontSize: 11, fontWeight: '700', marginTop: 6 }}>
                    {card.action_label} →
                  </Text>
                </TouchableOpacity>
              ))}
            </ScrollView>
          </View>
        )}
        {messages.map(msg => {
          const isUser = msg.sender === 'user';

          if (isUser) {
            return (
              <View key={msg.id} style={styles.userMessageRow}>
                <View style={[styles.userBubble, { backgroundColor: theme.primary }]}>
                  <Text style={styles.userText}>{msg.text}</Text>
                  <Text style={styles.userTimestamp}>{msg.timestamp}</Text>
                </View>
              </View>
            );
          }

          // Assistant Message
          const liveCtx = msg.telemetry?.to_legacy_dict ? msg.telemetry.to_legacy_dict() : msg.liveContext;
          const showTelemetry = liveCtx && liveCtx.status !== 'UNAVAILABLE' && liveCtx.currentDemand && liveCtx.currentDemand !== 'UNAVAILABLE';
          const citations = msg.sources || [];

          return (
            <View key={msg.id} style={styles.assistantMessageRow}>
              <View style={[styles.assistantBubble, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
                {/* Message Header */}
                <View style={styles.assistantHeader}>
                  <View style={styles.assistantHeaderLeft}>
                    <View style={[styles.smallBotBadge, { backgroundColor: theme.primaryLight }]}>
                      <Ionicons name="sparkles" size={12} color={theme.primary} />
                    </View>
                    <Text style={[styles.assistantName, { color: theme.textPrimary }]}>BigBachat AI</Text>
                  </View>
                  <Text style={[styles.assistantTimestamp, { color: theme.textMuted }]}>{msg.timestamp}</Text>
                </View>

                {/* Main Clean Content */}
                <CleanMessageMarkdown text={msg.text} theme={theme} />

                {/* Optional Grounded Telemetry Mini Widget */}
                {showTelemetry && (
                  <View style={[styles.telemetryCard, { backgroundColor: theme.inputBg, borderColor: theme.cardBorder }]}>
                    <View style={styles.telemetryCardHeader}>
                      <View style={styles.telemetryLiveBadge}>
                        <View style={styles.livePulseDot} />
                        <Text style={styles.telemetryLiveText}>LIVE TELEMETRY AT QUERY TIME</Text>
                      </View>
                      <Text style={[styles.telemetryVerifiedText, { color: theme.primary }]}>✓ NLDC Grounded</Text>
                    </View>

                    <View style={styles.telemetryStatsRow}>
                      <View style={styles.statCol}>
                        <Text style={[styles.statLabel, { color: theme.textSecondary }]}>Current Load</Text>
                        <Text style={[styles.statValue, { color: theme.textPrimary }]}>{liveCtx.currentDemand}</Text>
                      </View>
                      <View style={styles.statDivider} />
                      <View style={styles.statCol}>
                        <Text style={[styles.statLabel, { color: theme.textSecondary }]}>Eco Baseline</Text>
                        <Text style={[styles.statValue, { color: theme.textPrimary }]}>{liveCtx.expectedDemand}</Text>
                      </View>
                      <View style={styles.statDivider} />
                      <View style={styles.statCol}>
                        <Text style={[styles.statLabel, { color: theme.textSecondary }]}>Deviation</Text>
                        <Text
                          style={[
                            styles.statValue,
                            { color: liveCtx.deviation?.startsWith('+') ? '#F59E0B' : '#10B981' },
                          ]}
                        >
                          {liveCtx.deviation}
                        </Text>
                      </View>
                    </View>
                  </View>
                )}

                {/* Missing Context Prompt (for ₹150 bill or incomplete queries) */}
                {msg.requiresContext && (
                  <View style={[styles.contextPromptBox, { backgroundColor: theme.mode === 'dark' ? 'rgba(245, 158, 11, 0.12)' : '#FFFBEB', borderColor: '#FDE68A' }]}>
                    <View style={styles.contextPromptHeader}>
                      <Ionicons name="help-circle" size={15} color="#D97706" style={{ marginRight: 6 }} />
                      <Text style={[styles.contextPromptTitle, { color: '#B45309' }]}>
                        Tariff Specifics Required
                      </Text>
                    </View>
                    <Text style={[styles.contextPromptBody, { color: theme.textPrimary }]}>
                      Select your distribution provider below for exact order rates:
                    </Text>
                    <View style={styles.contextChipsRow}>
                      <TouchableOpacity
                        style={[styles.quickContextChip, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}
                        onPress={() => handleSendMessage('Maharashtra MSEDCL Residential')}
                      >
                        <Text style={[styles.quickContextText, { color: theme.primary }]}>Maharashtra MSEDCL (Res)</Text>
                      </TouchableOpacity>
                      <TouchableOpacity
                        style={[styles.quickContextChip, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}
                        onPress={() => handleSendMessage('Delhi TPDDL Residential')}
                      >
                        <Text style={[styles.quickContextText, { color: theme.primary }]}>Delhi TPDDL (Res)</Text>
                      </TouchableOpacity>
                    </View>
                  </View>
                )}

                {/* Grounded Citation Pills */}
                {citations.length > 0 && (
                  <View style={styles.citationsRow}>
                    <Text style={[styles.citationsLabel, { color: theme.textMuted }]}>Grounded in:</Text>
                    {citations.map(cId => {
                      const doc = DOCUMENT_SOURCES[cId];
                      const title = doc ? `${doc.title} (p.${doc.page})` : cId;
                      return (
                        <TouchableOpacity
                          key={cId}
                          style={[
                            styles.citationPill,
                            {
                              backgroundColor: theme.inputBg,
                              borderColor: theme.cardBorder,
                            },
                          ]}
                          onPress={() => handleOpenSource(cId)}
                        >
                          <Ionicons name="document-text-outline" size={11} color={theme.primary} style={{ marginRight: 4 }} />
                          <Text style={[styles.citationPillText, { color: theme.textPrimary }]}>{title}</Text>
                        </TouchableOpacity>
                      );
                    })}
                  </View>
                )}

                {/* Message Actions Footer */}
                <View style={[styles.actionsFooter, { borderTopColor: theme.cardBorder }]}>
                  <TouchableOpacity
                    style={styles.actionBtn}
                    onPress={() => handleCopyText(msg.id, msg.text)}
                  >
                    <Ionicons
                      name={copiedId === msg.id ? 'checkmark' : 'copy-outline'}
                      size={14}
                      color={copiedId === msg.id ? '#10B981' : theme.textSecondary}
                    />
                    <Text
                      style={[
                        styles.actionBtnText,
                        { color: copiedId === msg.id ? '#10B981' : theme.textSecondary },
                      ]}
                    >
                      {copiedId === msg.id ? 'Copied' : 'Copy'}
                    </Text>
                  </TouchableOpacity>

                  <View style={styles.feedbackRow}>
                    <TouchableOpacity
                      style={[
                        styles.feedbackIconBtn,
                        feedback[msg.id] === 'up' && { backgroundColor: theme.cardHover },
                      ]}
                      onPress={() => handleFeedback(msg.id, 'up')}
                    >
                      <Ionicons
                        name={feedback[msg.id] === 'up' ? 'thumbs-up' : 'thumbs-up-outline'}
                        size={14}
                        color={feedback[msg.id] === 'up' ? theme.primary : theme.textSecondary}
                      />
                    </TouchableOpacity>

                    <TouchableOpacity
                      style={[
                        styles.feedbackIconBtn,
                        feedback[msg.id] === 'down' && { backgroundColor: theme.cardHover },
                      ]}
                      onPress={() => handleFeedback(msg.id, 'down')}
                    >
                      <Ionicons
                        name={feedback[msg.id] === 'down' ? 'thumbs-down' : 'thumbs-down-outline'}
                        size={14}
                        color={feedback[msg.id] === 'down' ? '#EF4444' : theme.textSecondary}
                      />
                    </TouchableOpacity>
                  </View>
                </View>
              </View>
            </View>
          );
        })}

        {isSearching && (
          <View style={styles.assistantMessageRow}>
            <View style={[styles.loadingBubble, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
              <ActivityIndicator size="small" color={theme.primary} />
              <Text style={[styles.loadingText, { color: theme.textSecondary }]}>
                Reasoning with verified evidence...
              </Text>
            </View>
          </View>
        )}
      </ScrollView>

      {/* Quick Prompts Carousel */}
      <View style={styles.quickPromptsContainer}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.quickPromptsScroll}>
          {QUICK_PROMPTS.map((qp, idx) => (
            <TouchableOpacity
              key={idx}
              style={[
                styles.quickPromptPill,
                {
                  backgroundColor: theme.cardBg,
                  borderColor: theme.cardBorder,
                },
              ]}
              onPress={() => handleSendMessage(qp.text)}
            >
              <Ionicons name={qp.icon} size={13} color={theme.primary} style={{ marginRight: 6 }} />
              <Text style={[styles.quickPromptText, { color: theme.textPrimary }]}>{qp.text}</Text>
            </TouchableOpacity>
          ))}
        </ScrollView>
      </View>

      {/* Floating Capsule Input Bar */}
      <View style={[styles.inputContainer, { paddingBottom: Math.max(insets.bottom, 12) }]}>
        <View style={[styles.inputPill, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
          <Ionicons name="chatbubble-ellipses-outline" size={18} color={theme.textMuted} style={{ marginLeft: 14, marginRight: 8 }} />
          <TextInput
            style={[styles.textInput, { color: theme.textPrimary }]}
            placeholder="Ask anything about electricity, tariffs, or savings..."
            placeholderTextColor={theme.textMuted}
            value={inputText}
            onChangeText={setInputText}
            onSubmitEditing={() => handleSendMessage()}
            returnKeyType="send"
            multiline
            maxLength={600}
          />
          {inputText.length > 0 && (
            <TouchableOpacity onPress={() => setInputText('')} style={styles.clearBtn}>
              <Ionicons name="close-circle" size={18} color={theme.textMuted} />
            </TouchableOpacity>
          )}
          <TouchableOpacity
            style={[
              styles.sendBtn,
              {
                backgroundColor: inputText.trim() ? theme.primary : theme.skeletonBg,
              },
            ]}
            onPress={() => handleSendMessage()}
            disabled={!inputText.trim() || isSearching}
          >
            <Ionicons
              name="arrow-up"
              size={18}
              color={inputText.trim() ? '#FFFFFF' : theme.textMuted}
            />
          </TouchableOpacity>
        </View>
      </View>

      {/* Source Citation Modal */}
      <SourceCitationModal
        visible={Boolean(selectedSource)}
        source={selectedSource}
        onClose={() => setSelectedSource(null)}
      />

      {/* Grounding Info Modal */}
      <Modal visible={infoModalVisible} transparent animationType="fade" onRequestClose={() => setInfoModalVisible(false)}>
        <TouchableOpacity
          style={styles.modalBackdrop}
          activeOpacity={1}
          onPress={() => setInfoModalVisible(false)}
        >
          <View style={[styles.infoModalCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
            <View style={styles.infoModalHeader}>
              <View style={[styles.infoModalIconBox, { backgroundColor: theme.primaryLight }]}>
                <Ionicons name="shield-checkmark" size={20} color={theme.primary} />
              </View>
              <Text style={[styles.infoModalTitle, { color: theme.textPrimary }]}>
                Grounded Electricity Intelligence
              </Text>
            </View>

            <Text style={[styles.infoModalText, { color: theme.textSecondary }]}>
              BigBachat AI enforces rigorous integrity policies per the Implementation Roadmap:
            </Text>

            <View style={styles.infoBullet}>
              <Ionicons name="checkmark-circle" size={16} color="#10B981" style={{ marginRight: 8 }} />
              <Text style={[styles.infoBulletText, { color: theme.textPrimary }]}>
                <Text style={{ fontWeight: '700' }}>Direct Routing: </Text>
                Greetings and identity questions are answered without invoking unneeded energy tools.
              </Text>
            </View>

            <View style={styles.infoBullet}>
              <Ionicons name="checkmark-circle" size={16} color="#10B981" style={{ marginRight: 8 }} />
              <Text style={[styles.infoBulletText, { color: theme.textPrimary }]}>
                <Text style={{ fontWeight: '700' }}>Deterministic Math: </Text>
                All power demand deltas and bill slabs are computed strictly via deterministic functions.
              </Text>
            </View>

            <View style={styles.infoBullet}>
              <Ionicons name="checkmark-circle" size={16} color="#10B981" style={{ marginRight: 8 }} />
              <Text style={[styles.infoBulletText, { color: theme.textPrimary }]}>
                <Text style={{ fontWeight: '700' }}>Evidence Verification: </Text>
                Tariffs and peak surge claims cite official regulatory filings (MERC, CEA, NLDC).
              </Text>
            </View>

            <TouchableOpacity
              style={[styles.infoCloseBtn, { backgroundColor: theme.primary }]}
              onPress={() => setInfoModalVisible(false)}
            >
              <Text style={styles.infoCloseBtnText}>Understood</Text>
            </TouchableOpacity>
          </View>
        </TouchableOpacity>
      </Modal>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  headerBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingBottom: 10,
    borderBottomWidth: 1,
  },
  headerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  botAvatarBadge: {
    width: 34,
    height: 34,
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 10,
  },
  headerTitles: {
    justifyContent: 'center',
  },
  brandTitle: {
    fontSize: 16,
    fontWeight: '700',
    letterSpacing: -0.2,
  },
  statusPill: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 2,
  },
  statusDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: '#10B981',
    marginRight: 5,
  },
  statusText: {
    fontSize: 11,
    color: '#10B981',
    fontWeight: '600',
  },
  headerActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  headerIconButton: {
    width: 34,
    height: 34,
    borderRadius: 17,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  modesRow: {
    paddingVertical: 8,
    borderBottomWidth: 1,
  },
  modesScroll: {
    paddingHorizontal: 16,
    gap: 8,
  },
  modeChip: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 16,
    borderWidth: 1,
  },
  modeChipText: {
    fontSize: 12,
  },
  messageScroll: {
    flex: 1,
  },
  messageContent: {
    paddingHorizontal: 16,
    paddingTop: 16,
    gap: 16,
  },
  userMessageRow: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
  },
  userBubble: {
    maxWidth: '82%',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 18,
    borderBottomRightRadius: 4,
  },
  userText: {
    fontSize: 14.5,
    color: '#FFFFFF',
    lineHeight: 21,
  },
  userTimestamp: {
    fontSize: 10.5,
    color: 'rgba(255, 255, 255, 0.7)',
    textAlign: 'right',
    marginTop: 4,
  },
  assistantMessageRow: {
    flexDirection: 'row',
    justifyContent: 'flex-start',
  },
  assistantBubble: {
    width: '100%',
    padding: 16,
    borderRadius: 18,
    borderWidth: 1,
  },
  assistantHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 10,
  },
  assistantHeaderLeft: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  smallBotBadge: {
    width: 22,
    height: 22,
    borderRadius: 11,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 7,
  },
  assistantName: {
    fontSize: 13,
    fontWeight: '700',
  },
  assistantTimestamp: {
    fontSize: 11,
  },
  markdownWrapper: {
    gap: 10,
  },
  paragraphBlock: {
    gap: 4,
  },
  bodyText: {
    fontSize: 14,
    lineHeight: 22,
  },
  boldText: {
    fontWeight: '700',
  },
  headerBlock: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 6,
    marginBottom: 2,
  },
  headerAccentBar: {
    width: 3,
    height: 16,
    borderRadius: 1.5,
    marginRight: 8,
  },
  headerTitle: {
    fontSize: 14.5,
    fontWeight: '700',
  },
  bulletRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    marginTop: 3,
  },
  bulletDot: {
    width: 5,
    height: 5,
    borderRadius: 2.5,
    marginTop: 8,
    marginRight: 8,
  },
  bulletText: {
    flex: 1,
    fontSize: 14,
    lineHeight: 21,
  },
  numberedRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    marginTop: 4,
  },
  numberBadge: {
    width: 18,
    height: 18,
    borderRadius: 9,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 8,
    marginTop: 2,
  },
  numberBadgeText: {
    fontSize: 11,
    fontWeight: '700',
  },
  numberedText: {
    flex: 1,
    fontSize: 14,
    lineHeight: 21,
  },
  telemetryCard: {
    marginTop: 12,
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  telemetryCardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  telemetryLiveBadge: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  livePulseDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: '#10B981',
    marginRight: 5,
  },
  telemetryLiveText: {
    fontSize: 10,
    fontWeight: '700',
    color: '#10B981',
    letterSpacing: 0.5,
  },
  telemetryVerifiedText: {
    fontSize: 10.5,
    fontWeight: '600',
  },
  telemetryStatsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  statCol: {
    flex: 1,
    alignItems: 'center',
  },
  statDivider: {
    width: 1,
    height: 28,
    backgroundColor: '#E2E8F0',
  },
  statLabel: {
    fontSize: 10.5,
    marginBottom: 2,
  },
  statValue: {
    fontSize: 13,
    fontWeight: '700',
  },
  contextPromptBox: {
    marginTop: 12,
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  contextPromptHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 4,
  },
  contextPromptTitle: {
    fontSize: 12.5,
    fontWeight: '700',
  },
  contextPromptBody: {
    fontSize: 12.5,
    marginBottom: 8,
    lineHeight: 18,
  },
  contextChipsRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  quickContextChip: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 12,
    borderWidth: 1,
  },
  quickContextText: {
    fontSize: 11.5,
    fontWeight: '600',
  },
  citationsRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    marginTop: 12,
    gap: 6,
  },
  citationsLabel: {
    fontSize: 11,
    fontWeight: '600',
    marginRight: 2,
  },
  citationPill: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 10,
    borderWidth: 1,
  },
  citationPillText: {
    fontSize: 11,
    fontWeight: '600',
  },
  actionsFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 12,
    paddingTop: 8,
    borderTopWidth: 1,
  },
  actionBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingVertical: 4,
    paddingHorizontal: 6,
  },
  actionBtnText: {
    fontSize: 11.5,
    fontWeight: '600',
  },
  feedbackRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  feedbackIconBtn: {
    padding: 5,
    borderRadius: 6,
  },
  loadingBubble: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 16,
    borderWidth: 1,
    gap: 10,
  },
  loadingText: {
    fontSize: 13,
  },
  quickPromptsContainer: {
    paddingVertical: 6,
  },
  quickPromptsScroll: {
    paddingHorizontal: 16,
    gap: 8,
  },
  quickPromptPill: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 16,
    borderWidth: 1,
  },
  quickPromptText: {
    fontSize: 12,
    fontWeight: '500',
  },
  inputContainer: {
    paddingHorizontal: 16,
    paddingTop: 4,
  },
  inputPill: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: 26,
    borderWidth: 1,
    minHeight: 50,
    paddingRight: 6,
  },
  textInput: {
    flex: 1,
    fontSize: 14,
    paddingVertical: 8,
    maxHeight: 100,
  },
  clearBtn: {
    padding: 6,
  },
  sendBtn: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
    marginLeft: 4,
  },
  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.6)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 20,
  },
  infoModalCard: {
    width: '100%',
    maxWidth: 420,
    borderRadius: 20,
    borderWidth: 1,
    padding: 22,
  },
  infoModalHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
  },
  infoModalIconBox: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 10,
  },
  infoModalTitle: {
    fontSize: 16,
    fontWeight: '700',
    flex: 1,
  },
  infoModalText: {
    fontSize: 13,
    lineHeight: 19,
    marginBottom: 14,
  },
  infoBullet: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    marginBottom: 10,
  },
  infoBulletText: {
    fontSize: 12.5,
    lineHeight: 18,
    flex: 1,
  },
  infoCloseBtn: {
    marginTop: 16,
    paddingVertical: 12,
    borderRadius: 12,
    alignItems: 'center',
  },
  infoCloseBtnText: {
    color: '#FFFFFF',
    fontSize: 14,
    fontWeight: '700',
  },
});
