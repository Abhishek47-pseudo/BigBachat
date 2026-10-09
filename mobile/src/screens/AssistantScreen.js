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
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import Header from '../components/Header';
import SourceCitationModal from '../components/SourceCitationModal';
import { DOCUMENT_SOURCES, INITIAL_CHAT_MESSAGES } from '../data/mockData';
import { sendChatMessage, sendMultiAgentChatMessage } from '../services/api';

const AGENT_MODES = [
  { id: 'panel', label: '🤝 BigBachat Team', icon: 'people-outline' },
  { id: 'agent_dispatcher', label: '🌱 Green Grid & Reliability', icon: 'flash-outline' },
  { id: 'agent_tamper', label: '🛡️ Meter Safety & Accuracy', icon: 'shield-checkmark-outline' },
  { id: 'agent_economist', label: '💰 Bill Reduction Advisor', icon: 'cash-outline' },
  { id: 'agent_forecaster', label: '📊 Smart Trend & Planning', icon: 'trending-up-outline' },
];

export default function AssistantScreen({ initialQuery, onClearInitialQuery }) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();
  const [messages, setMessages] = useState(INITIAL_CHAT_MESSAGES);
  const [inputText, setInputText] = useState('');
  const [isSearching, setIsSearching] = useState(false);
  const [errorState, setErrorState] = useState(false);
  const [selectedSource, setSelectedSource] = useState(null);
  const [infoModalVisible, setInfoModalVisible] = useState(false);
  const [activeAgentMode, setActiveAgentMode] = useState('panel');
  const [expandedTraces, setExpandedTraces] = useState({});
  const scrollViewRef = useRef();

  // Handle queries passed in from Overview or Anomalies
  useEffect(() => {
    if (initialQuery) {
      handleSendMessage(initialQuery);
      if (onClearInitialQuery) onClearInitialQuery();
    }
  }, [initialQuery]);

  // Auto-scroll on keyboard open so recent messages / preview stay in view
  useEffect(() => {
    const showEvent = Platform.OS === 'ios' ? 'keyboardWillShow' : 'keyboardDidShow';
    const sub = Keyboard.addListener(showEvent, () => {
      setTimeout(() => {
        scrollViewRef.current?.scrollToEnd({ animated: true });
      }, 100);
    });
    return () => sub.remove();
  }, []);

  const [suggestedChips, setSuggestedChips] = useState([
    'How can I lower my electricity bill tonight?',
    'When is the cheapest & greenest time to run appliances?',
    'Why did power use spike today, and how to avoid extra charges?',
    'How do peak electricity rates affect my monthly budget?',
  ]);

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
    setErrorState(false);

    // Scroll to bottom
    setTimeout(() => scrollViewRef.current?.scrollToEnd({ animated: true }), 100);

    try {
      // Call Multi-Agent API via FastAPI Backend
      let aiData;
      try {
        aiData = await sendMultiAgentChatMessage(text.trim(), { mode: activeAgentMode });
      } catch (agentErr) {
        aiData = await sendChatMessage(text.trim());
      }

      const responseMsg = {
        id: `asst-${Date.now()}`,
        sender: 'assistant',
        text: aiData.synthesized_directive || aiData.text || aiData.reply,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        liveContext: aiData.live_context || aiData.liveContext,
        sources: aiData.all_citations || aiData.sources || [],
        isInsufficient: aiData.isInsufficient || false,
        consensusScore: aiData.consensus_score,
        deliberationTraces: aiData.deliberation_traces || [],
        actionPlan: aiData.action_plan || [],
        primaryAgent: aiData.primary_agent || 'Energy Assistant',
      };

      if (aiData.suggestedFollowUps && aiData.suggestedFollowUps.length > 0) {
        setSuggestedChips(aiData.suggestedFollowUps);
      }

      setMessages(prev => [...prev, responseMsg]);
    } catch (err) {
      console.warn('Backend call failed, using grounded local knowledge:', err);
      // Grounded fallback
      const lower = text.toLowerCase();
      let responseMsg;

      if (lower.includes('yesterday') || lower.includes('19 sep')) {
        responseMsg = {
          id: `asst-${Date.now()}`,
          sender: 'assistant',
          text:
            'On 19 September, community power use reached **7,050 MW** at 15:15 (+4.0% above normal). High temperatures caused heavy AC usage across the city.\n\n' +
            '**💰 BigBachat Savings Tip:** Shifting your heaviest cooling or laundry by even 1 hour can dodge peak surcharges and keep monthly bills predictable.\n\n' +
            '**🌱 Green Energy Tip:** When demand stays near baseline, clean solar energy supplies a larger share of the power pool, keeping air cleaner.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          liveContext: {
            currentDemand: '7,050 MW',
            expectedDemand: '6,780 MW',
            deviation: '+4.0%',
          },
          sources: ['src-1'],
        };
      } else if (lower.includes('peak') || lower.includes('management') || lower.includes('guideline') || lower.includes('bill')) {
        responseMsg = {
          id: `asst-${Date.now()}`,
          sender: 'assistant',
          text:
            'Peak electricity hours (typically **6:00 PM to 10:00 PM**) are the most expensive time of day, with power rates up to **25% higher** under official tariff rules [src-3].\n\n' +
            '**💰 How to save money:**\n' +
            '1. Run washing machines, water pumps, and dishwashers during off-peak morning or late-night hours.\n' +
            '2. Keep AC thermostats set to 24°C to save up to ₹400 every month.\n\n' +
            '**🌱 Planet Benefits:** Lowering peak demand prevents dirty fossil-fuel peaker generators from running, cutting neighborhood carbon emissions.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          sources: ['src-2', 'src-3'],
        };
      } else {
        responseMsg = {
          id: `asst-${Date.now()}`,
          sender: 'assistant',
          text:
            'Right now, power usage is **7,420 MW** (**+8.3%** above our normal eco-target). Afternoon heat and simultaneous cooling demand pushed usage into the expensive surcharge zone.\n\n' +
            '**💡 Recommended Action:** Avoid running high-wattage appliances until after 10 PM to protect your budget and relieve pressure on the green power grid.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          liveContext: {
            currentDemand: '7,420 MW',
            expectedDemand: '6,850 MW',
            deviation: '+8.3%',
          },
          sources: ['src-1', 'src-2'],
        };
      }

      setMessages(prev => [...prev, responseMsg]);
    } finally {
      setIsSearching(false);
      setTimeout(() => scrollViewRef.current?.scrollToEnd({ animated: true }), 100);
    }
  };

  const handleRetry = () => {
    setErrorState(false);
    handleSendMessage('Why was demand high today?');
  };

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: theme.bg }]}
      behavior={Platform.OS === 'ios' ? 'padding' : Platform.OS === 'android' ? 'height' : undefined}
      keyboardVerticalOffset={Platform.OS === 'ios' ? insets.top : 0}
    >
      {/* Header with info icon for grounded explanation */}
      <View style={[styles.headerContainer, { backgroundColor: theme.headerBg, borderBottomColor: theme.headerBorder }]}>
        <View style={styles.headerLeft}>
          <View style={[styles.sparkleIcon, { backgroundColor: theme.primaryLight }]}>
            <Ionicons name="sparkles" size={17} color={theme.primary} />
          </View>
          <View>
            <Text style={[styles.headerTitle, { color: theme.textPrimary }]}>BigBachat Assistant</Text>
            <Text style={[styles.headerSubtitle, { color: theme.textSecondary }]}>
              Your 24/7 Energy &amp; Bill Savings Companion
            </Text>
          </View>
        </View>

        <TouchableOpacity
          onPress={() => setInfoModalVisible(true)}
          style={[styles.infoBtn, { backgroundColor: theme.cardHover }]}
          accessibilityLabel="AI Grounding Info"
        >
          <Ionicons name="information-circle-outline" size={20} color={theme.accent} />
        </TouchableOpacity>
      </View>

      {/* Multi-Agent Operations Mode Bar */}
      <View style={[styles.agentBarContainer, { backgroundColor: theme.cardBgElevated, borderBottomColor: theme.cardBorder }]}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.agentBarContent}>
          {AGENT_MODES.map(mode => {
            const isSelected = activeAgentMode === mode.id;
            return (
              <TouchableOpacity
                key={mode.id}
                style={[
                  styles.agentModeChip,
                  {
                    backgroundColor: isSelected ? theme.primary : theme.cardBg,
                    borderColor: isSelected ? theme.primary : theme.cardBorder,
                  },
                ]}
                onPress={() => setActiveAgentMode(mode.id)}
                activeOpacity={0.7}
              >
                <Ionicons
                  name={mode.icon}
                  size={13}
                  color={isSelected ? '#FFFFFF' : theme.textSecondary}
                />
                <Text
                  style={[
                    styles.agentModeText,
                    { color: isSelected ? '#FFFFFF' : theme.textPrimary, fontWeight: isSelected ? '700' : '500' },
                  ]}
                >
                  {mode.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </ScrollView>
      </View>

      <ScrollView
        ref={scrollViewRef}
        style={styles.chatArea}
        contentContainerStyle={styles.chatContent}
        showsVerticalScrollIndicator={false}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode={Platform.OS === 'ios' ? 'interactive' : 'on-drag'}
      >
        {/* Suggested Prompts Banner */}
        <View style={styles.suggestedContainer}>
          <Text style={[styles.suggestedTitle, { color: theme.textMuted }]}>
            SUGGESTED INVESTIGATIONS
          </Text>
          <View style={styles.chipsWrap}>
            {suggestedChips.map((prompt, idx) => (
              <TouchableOpacity
                key={idx}
                style={[
                  styles.promptChip,
                  {
                    backgroundColor: theme.cardBg,
                    borderColor: theme.cardBorder,
                  },
                ]}
                onPress={() => handleSendMessage(prompt)}
                activeOpacity={0.7}
              >
                <Ionicons name="search-outline" size={12} color={theme.primary} />
                <Text style={[styles.promptChipText, { color: theme.textPrimary }]}>
                  {prompt}
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>

        {/* Message Bubbles */}
        {messages.map(msg => {
          const isUser = msg.sender === 'user';

          if (isUser) {
            return (
              <View key={msg.id} style={styles.userBubbleContainer}>
                <View style={[styles.userBubble, { backgroundColor: theme.primary }]}>
                  <Text style={styles.userBubbleText}>{msg.text}</Text>
                  <Text style={styles.userTimestamp}>{msg.timestamp}</Text>
                </View>
              </View>
            );
          }

          // Special State: Insufficient Information Card
          if (msg.isInsufficient) {
            return (
              <View key={msg.id} style={styles.assistantBubbleContainer}>
                <View
                  style={[
                    styles.insufficientCard,
                    {
                      backgroundColor: theme.cardBg,
                      borderColor: theme.warningBorder,
                    },
                  ]}
                >
                  <View style={styles.insufficientHeader}>
                    <Ionicons name="help-circle-outline" size={18} color={theme.warning} />
                    <Text style={[styles.insufficientTitle, { color: theme.warning }]}>
                      Insufficient Document Evidence
                    </Text>
                  </View>
                  <Text style={[styles.assistantText, { color: theme.textPrimary }]}>
                    {msg.text}
                  </Text>
                </View>
              </View>
            );
          }

          // Assistant Bubble
          return (
            <View key={msg.id} style={styles.assistantBubbleContainer}>
              {/* Analytics Context Card (Inline card showing telemetry used) */}
              {msg.liveContext && (
                <View
                  style={[
                    styles.liveContextCard,
                    {
                      backgroundColor: theme.cardBgElevated,
                      borderColor: theme.accent,
                    },
                  ]}
                >
                  <View style={styles.liveContextTitleRow}>
                    <Ionicons name="pulse" size={12} color={theme.accent} />
                    <Text style={[styles.liveContextLabel, { color: theme.accent }]}>
                      LIVE POWER USAGE &amp; SAVINGS BASELINE
                    </Text>
                  </View>
                  <Text style={[styles.liveContextData, { color: theme.textPrimary }]}>
                    Power In Use: <Text style={styles.boldMono}>{msg.liveContext.currentDemand}</Text> · Eco-Target:{' '}
                    <Text style={styles.boldMono}>{msg.liveContext.expectedDemand}</Text> · Surge:{' '}
                    <Text style={{ color: theme.danger, fontWeight: '700' }}>
                      {msg.liveContext.deviation}
                    </Text>
                  </Text>
                </View>
              )}

              <View
                style={[
                  styles.assistantBubble,
                  {
                    backgroundColor: theme.cardBg,
                    borderColor: theme.cardBorder,
                  },
                ]}
              >
                {/* Multi-Agent Consensus Score Badge */}
                {msg.consensusScore !== undefined && (
                  <View style={[styles.consensusBadge, { backgroundColor: theme.primaryLight, borderColor: theme.primaryBorder }]}>
                    <Ionicons name="people" size={13} color={theme.primary} />
                    <Text style={[styles.consensusBadgeText, { color: theme.primary }]}>
                      BigBachat Advisory Panel ({msg.consensusScore}% Consensus)
                    </Text>
                  </View>
                )}

                {/* Collapsible Specialist Deliberations */}
                {msg.deliberationTraces && msg.deliberationTraces.length > 0 && (
                  <View style={styles.deliberationsWrap}>
                    <TouchableOpacity
                      style={[styles.traceToggleBtn, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}
                      onPress={() => setExpandedTraces(prev => ({ ...prev, [msg.id]: !prev[msg.id] }))}
                      activeOpacity={0.7}
                    >
                      <Ionicons name="git-network-outline" size={13} color={theme.accent} />
                      <Text style={[styles.traceToggleText, { color: theme.textPrimary }]}>
                        {expandedTraces[msg.id] ? 'Hide' : 'Inspect'} advice from {msg.deliberationTraces.length} Savings &amp; Eco Advisors
                      </Text>
                      <Ionicons
                        name={expandedTraces[msg.id] ? 'chevron-up' : 'chevron-down'}
                        size={13}
                        color={theme.textMuted}
                      />
                    </TouchableOpacity>

                    {expandedTraces[msg.id] && (
                      <View style={styles.tracesList}>
                        {msg.deliberationTraces.map((trace, tIdx) => (
                          <View
                            key={tIdx}
                            style={[styles.traceCard, { backgroundColor: theme.cardBgElevated, borderColor: theme.cardBorder }]}
                          >
                            <View style={styles.traceHeader}>
                              <Ionicons name="shield-checkmark" size={13} color={theme.primary} />
                              <Text style={[styles.traceAgentName, { color: theme.textPrimary }]}>
                                {trace.agent_name}
                              </Text>
                              <Text style={[styles.traceRole, { color: theme.textMuted }]}>
                                · {trace.agent_role}
                              </Text>
                            </View>
                            <Text style={[styles.tracePerspective, { color: theme.textSecondary }]}>
                              {trace.perspective}
                            </Text>
                            {trace.recommended_action ? (
                              <View style={[styles.traceActionBox, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
                                <Text style={[styles.traceActionLabel, { color: theme.accent }]}>Action Tip:</Text>
                                <Text style={[styles.traceActionText, { color: theme.textPrimary }]}>
                                  {trace.recommended_action}
                                </Text>
                              </View>
                            ) : null}
                          </View>
                        ))}
                      </View>
                    )}
                  </View>
                )}

                <Text style={[styles.assistantText, { color: theme.textPrimary }]}>
                  {msg.text}
                </Text>

                {/* Sources Section with clickable chips */}
                {msg.sources && msg.sources.length > 0 && (
                  <View style={[styles.sourcesSection, { borderTopColor: theme.cardBorder }]}>
                    <Text style={[styles.sourcesHeader, { color: theme.textMuted }]}>
                      CITED SOURCES:
                    </Text>
                    <View style={styles.sourcesChipsRow}>
                      {msg.sources.map(srcId => {
                        const src = DOCUMENT_SOURCES[srcId];
                        if (!src) return null;
                        return (
                          <TouchableOpacity
                            key={srcId}
                            style={[
                              styles.sourceChip,
                              {
                                backgroundColor: theme.cardHover,
                                borderColor: theme.primaryBorder,
                              },
                            ]}
                            onPress={() => setSelectedSource(src)}
                            activeOpacity={0.7}
                          >
                            <Ionicons name="document-text-outline" size={12} color={theme.primary} />
                            <Text style={[styles.sourceChipText, { color: theme.textPrimary }]}>
                              {src.title} · p. {src.page}
                            </Text>
                            <Ionicons name="chevron-forward" size={11} color={theme.textMuted} />
                          </TouchableOpacity>
                        );
                      })}
                    </View>
                  </View>
                )}

                <Text style={[styles.assistantTimestamp, { color: theme.textMuted }]}>
                  {msg.timestamp}
                </Text>
              </View>
            </View>
          );
        })}

        {/* Loading Indicator State */}
        {isSearching && (
          <View style={styles.loadingBubbleContainer}>
            <View
              style={[
                styles.loadingBubble,
                {
                  backgroundColor: theme.cardBg,
                  borderColor: theme.cardBorder,
                },
              ]}
            >
              <ActivityIndicator size="small" color={theme.primary} />
              <Text style={[styles.loadingText, { color: theme.textSecondary }]}>
                Searching indexed documents…
              </Text>
            </View>
          </View>
        )}

        {/* Error State with Retry Button */}
        {errorState && (
          <View
            style={[
              styles.errorCard,
              {
                backgroundColor: theme.dangerBg,
                borderColor: theme.dangerBorder,
              },
            ]}
          >
            <View style={styles.errorTextRow}>
              <Ionicons name="alert-circle" size={16} color={theme.danger} />
              <Text style={[styles.errorText, { color: theme.danger }]}>
                Failed to retrieve document passages.
              </Text>
            </View>
            <TouchableOpacity onPress={handleRetry} style={styles.retryBtn}>
              <Text style={[styles.retryBtnText, { color: theme.danger }]}>Retry Query</Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>

      {/* Input Bar */}
      <View
        style={[
          styles.inputBar,
          {
            backgroundColor: theme.tabBarBg,
            borderTopColor: theme.cardBorder,
          },
        ]}
      >
        <TextInput
          style={[
            styles.textInput,
            {
              backgroundColor: theme.inputBg,
              borderColor: theme.inputBorder,
              color: theme.textPrimary,
            },
          ]}
          placeholder="Ask how to cut electricity bills, find green hours, or save energy…"
          placeholderTextColor={theme.textMuted}
          value={inputText}
          onChangeText={setInputText}
          onFocus={() => {
            setTimeout(() => {
              scrollViewRef.current?.scrollToEnd({ animated: true });
            }, 150);
          }}
          onSubmitEditing={() => handleSendMessage()}
          returnKeyType="send"
        />

        {/* Mic Placeholder */}
        <TouchableOpacity
          style={[styles.inputIconBtn, { backgroundColor: theme.cardHover }]}
          accessibilityLabel="Voice Input Placeholder"
        >
          <Ionicons name="mic-outline" size={18} color={theme.textSecondary} />
        </TouchableOpacity>

        {/* Send Button */}
        <TouchableOpacity
          style={[styles.sendBtn, { backgroundColor: theme.primary }]}
          onPress={() => handleSendMessage()}
          disabled={!inputText.trim() && !isSearching}
          activeOpacity={0.8}
        >
          <Ionicons name="arrow-up" size={18} color="#FFFFFF" />
        </TouchableOpacity>
      </View>

      {/* Source Citation Bottom Sheet Modal */}
      <SourceCitationModal
        visible={!!selectedSource}
        source={selectedSource}
        onClose={() => setSelectedSource(null)}
      />

      {/* Grounding Explanation Info Modal */}
      <Modal
        visible={infoModalVisible}
        transparent
        animationType="fade"
        onRequestClose={() => setInfoModalVisible(false)}
      >
        <TouchableOpacity
          style={[styles.infoOverlay, { backgroundColor: theme.modalOverlay }]}
          activeOpacity={1}
          onPress={() => setInfoModalVisible(false)}
        >
          <View
            style={[styles.infoCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}
            onStartShouldSetResponder={() => true}
          >
            <View style={styles.infoModalHeader}>
              <Ionicons name="shield-checkmark" size={24} color={theme.primary} />
              <Text style={[styles.infoModalTitle, { color: theme.textPrimary }]}>
                Citations &amp; Grounding
              </Text>
            </View>
            <Text style={[styles.infoModalBody, { color: theme.textSecondary }]}>
              Every recommendation provided by the BigBachat Energy Assistant is backed by
              official electricity reports, consumer tariff rules, and live smart meter readings.
            </Text>
            <Text style={[styles.infoModalBody, { color: theme.textSecondary, marginTop: 8 }]}>
              Tap on any cited source chip beneath a response to view the exact passage, document
              author, and publication page.
            </Text>
            <TouchableOpacity
              style={[styles.infoDoneBtn, { backgroundColor: theme.primary }]}
              onPress={() => setInfoModalVisible(false)}
            >
              <Text style={styles.infoDoneText}>Understood</Text>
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
  headerContainer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
  },
  headerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  sparkleIcon: {
    width: 32,
    height: 32,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerTitle: {
    fontSize: 16,
    fontWeight: '800',
  },
  headerSubtitle: {
    fontSize: 11,
    marginTop: 1,
  },
  infoBtn: {
    width: 34,
    height: 34,
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
  },
  chatArea: {
    flex: 1,
  },
  chatContent: {
    padding: 16,
    paddingBottom: 24,
    gap: 14,
  },
  suggestedContainer: {
    marginBottom: 6,
  },
  suggestedTitle: {
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.5,
    marginBottom: 8,
  },
  chipsWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  promptChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 18,
    borderWidth: 1,
  },
  promptChipText: {
    fontSize: 12,
    fontWeight: '500',
  },
  userBubbleContainer: {
    alignItems: 'flex-end',
  },
  userBubble: {
    maxWidth: '82%',
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 16,
    borderBottomRightRadius: 4,
  },
  userBubbleText: {
    color: '#FFFFFF',
    fontSize: 14,
    lineHeight: 19,
  },
  userTimestamp: {
    color: 'rgba(255, 255, 255, 0.7)',
    fontSize: 10,
    alignSelf: 'flex-end',
    marginTop: 4,
  },
  assistantBubbleContainer: {
    alignItems: 'flex-start',
    gap: 6,
  },
  liveContextCard: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 10,
    borderWidth: 1,
    maxWidth: '92%',
  },
  liveContextTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginBottom: 2,
  },
  liveContextLabel: {
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  liveContextData: {
    fontSize: 11,
    lineHeight: 16,
  },
  boldMono: {
    fontFamily: 'monospace',
    fontWeight: '700',
  },
  assistantBubble: {
    maxWidth: '92%',
    padding: 14,
    borderRadius: 16,
    borderTopLeftRadius: 4,
    borderWidth: 1,
  },
  assistantText: {
    fontSize: 14,
    lineHeight: 20,
  },
  assistantTimestamp: {
    fontSize: 10,
    marginTop: 8,
  },
  sourcesSection: {
    borderTopWidth: 1,
    marginTop: 10,
    paddingTop: 8,
    gap: 6,
  },
  sourcesHeader: {
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.5,
  },
  sourcesChipsRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  sourceChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 6,
    borderWidth: 1,
  },
  sourceChipText: {
    fontSize: 11,
    fontWeight: '600',
  },
  insufficientCard: {
    maxWidth: '92%',
    padding: 14,
    borderRadius: 14,
    borderWidth: 1,
    gap: 8,
  },
  insufficientHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  insufficientTitle: {
    fontSize: 13,
    fontWeight: '700',
  },
  loadingBubbleContainer: {
    alignItems: 'flex-start',
  },
  loadingBubble: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 14,
    borderWidth: 1,
  },
  loadingText: {
    fontSize: 12,
    fontWeight: '500',
  },
  errorCard: {
    padding: 12,
    borderRadius: 10,
    borderWidth: 1,
    gap: 8,
  },
  errorTextRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  errorText: {
    fontSize: 12,
    fontWeight: '600',
  },
  retryBtn: {
    alignSelf: 'flex-end',
  },
  retryBtnText: {
    fontSize: 12,
    fontWeight: '700',
    textDecorationLine: 'underline',
  },
  inputBar: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderTopWidth: 1,
    gap: 8,
  },
  textInput: {
    flex: 1,
    height: 42,
    borderRadius: 21,
    borderWidth: 1,
    paddingHorizontal: 16,
    fontSize: 13,
  },
  inputIconBtn: {
    width: 38,
    height: 38,
    borderRadius: 19,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendBtn: {
    width: 38,
    height: 38,
    borderRadius: 19,
    alignItems: 'center',
    justifyContent: 'center',
  },
  infoOverlay: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
  },
  infoCard: {
    width: '100%',
    maxWidth: 340,
    borderRadius: 18,
    borderWidth: 1,
    padding: 20,
    gap: 8,
  },
  infoModalHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginBottom: 4,
  },
  infoModalTitle: {
    fontSize: 17,
    fontWeight: '700',
  },
  infoModalBody: {
    fontSize: 13,
    lineHeight: 18,
  },
  infoDoneBtn: {
    marginTop: 12,
    paddingVertical: 12,
    borderRadius: 10,
    alignItems: 'center',
  },
  infoDoneText: {
    color: '#FFFFFF',
    fontSize: 14,
    fontWeight: '700',
  },
  agentBarContainer: {
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderBottomWidth: 1,
  },
  agentBarContent: {
    gap: 8,
  },
  agentModeChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 6,
    paddingHorizontal: 12,
    borderRadius: 18,
    borderWidth: 1,
  },
  agentModeText: {
    fontSize: 12,
  },
  consensusBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 4,
    paddingHorizontal: 10,
    borderRadius: 12,
    borderWidth: 1,
    alignSelf: 'flex-start',
    marginBottom: 8,
  },
  consensusBadgeText: {
    fontSize: 11,
    fontWeight: '700',
  },
  deliberationsWrap: {
    marginBottom: 10,
  },
  traceToggleBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 6,
    paddingHorizontal: 10,
    borderRadius: 8,
    borderWidth: 1,
  },
  traceToggleText: {
    fontSize: 11,
    fontWeight: '600',
    flex: 1,
    marginLeft: 6,
  },
  tracesList: {
    marginTop: 8,
    gap: 6,
  },
  traceCard: {
    padding: 10,
    borderRadius: 10,
    borderWidth: 1,
    gap: 4,
  },
  traceHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  traceAgentName: {
    fontSize: 12,
    fontWeight: '700',
  },
  traceRole: {
    fontSize: 10,
  },
  tracePerspective: {
    fontSize: 11,
    lineHeight: 16,
  },
  traceActionBox: {
    marginTop: 4,
    padding: 6,
    borderRadius: 6,
    borderWidth: 1,
    flexDirection: 'row',
    gap: 4,
  },
  traceActionLabel: {
    fontSize: 10,
    fontWeight: '700',
  },
  traceActionText: {
    fontSize: 10,
    flex: 1,
    lineHeight: 14,
  },
});
