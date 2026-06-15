import type { Conversation, Message } from '$lib/types/chat';

const STORAGE_KEY = 'krysa_chat_conversations';

function loadFromStorage(): Conversation[] {
  if (typeof window === 'undefined') return [];
  try {
    const data = localStorage.getItem(STORAGE_KEY);
    if (data) return JSON.parse(data);
  } catch { /* ignore parse errors */ }
  return [];
}

function saveToStorage(conversations: Conversation[]) {
  if (typeof window === 'undefined') return;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations));
  } catch { /* ignore quota errors */ }
}

function createChatStore() {
  let conversations = $state<Conversation[]>(loadFromStorage());
  let activeConversationId = $state<string | null>(null);
  let isStreaming = $state(false);
  let searchQuery = $state('');

  // Set active to most recent on init
  if (conversations.length > 0 && !activeConversationId) {
    activeConversationId = conversations[0].id;
  }

  const activeConversation = $derived(
    conversations.find((c) => c.id === activeConversationId) ?? null
  );

  const filteredConversations = $derived(() => {
    if (!searchQuery.trim()) return conversations;
    const q = searchQuery.toLowerCase();
    return conversations.filter(
      (c) =>
        c.title.toLowerCase().includes(q) ||
        c.messages.some((m) => m.content.toLowerCase().includes(q))
    );
  });

  const pinnedConversations = $derived(
    conversations.filter((c) => c.pinned)
  );

  const unpinnedConversations = $derived(
    conversations.filter((c) => !c.pinned)
  );

  function persist() {
    saveToStorage(conversations);
  }

  function createConversation(): Conversation {
    const conv: Conversation = {
      id: crypto.randomUUID(),
      title: 'New Chat',
      messages: [],
      pinned: false,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    conversations = [conv, ...conversations];
    activeConversationId = conv.id;
    persist();
    return conv;
  }

  function setActiveConversation(id: string) {
    activeConversationId = id;
  }

  function addMessage(conversationId: string, message: Message) {
    conversations = conversations.map((c) => {
      if (c.id !== conversationId) return c;
      return {
        ...c,
        messages: [...c.messages, message],
        updatedAt: new Date().toISOString(),
      };
    });
    persist();
  }

  function updateMessage(conversationId: string, messageId: string, content: string) {
    conversations = conversations.map((c) => {
      if (c.id !== conversationId) return c;
      return {
        ...c,
        messages: c.messages.map((m) =>
          m.id === messageId ? { ...m, content, edited: true } : m
        ),
        updatedAt: new Date().toISOString(),
      };
    });
    persist();
  }

  function removeMessagesAfter(conversationId: string, messageId: string) {
    conversations = conversations.map((c) => {
      if (c.id !== conversationId) return c;
      const idx = c.messages.findIndex((m) => m.id === messageId);
      if (idx === -1) return c;
      return {
        ...c,
        messages: c.messages.slice(0, idx),
        updatedAt: new Date().toISOString(),
      };
    });
    persist();
  }

  function updateStreamingMessage(conversationId: string, messageId: string, chunk: string) {
    conversations = conversations.map((c) => {
      if (c.id !== conversationId) return c;
      return {
        ...c,
        messages: c.messages.map((m) =>
          m.id === messageId ? { ...m, content: m.content + chunk } : m
        ),
      };
    });
  }

  function finalizeStreamingMessage(conversationId: string, messageId: string) {
    conversations = conversations.map((c) => {
      if (c.id !== conversationId) return c;
      return {
        ...c,
        messages: c.messages.map((m) =>
          m.id === messageId ? { ...m, isStreaming: false } : m
        ),
        updatedAt: new Date().toISOString(),
      };
    });
    persist();
  }

  function togglePin(conversationId: string) {
    conversations = conversations.map((c) =>
      c.id === conversationId ? { ...c, pinned: !c.pinned } : c
    );
    persist();
  }

  function deleteConversation(conversationId: string) {
    conversations = conversations.filter((c) => c.id !== conversationId);
    if (activeConversationId === conversationId) {
      activeConversationId = conversations[0]?.id ?? null;
    }
    persist();
  }

  function updateTitle(conversationId: string, title: string) {
    conversations = conversations.map((c) =>
      c.id === conversationId ? { ...c, title } : c
    );
    persist();
  }

  function setSearchQuery(query: string) {
    searchQuery = query;
  }

  function setIsStreaming(value: boolean) {
    isStreaming = value;
  }

  return {
    get conversations() { return conversations; },
    get activeConversation() { return activeConversation; },
    get activeConversationId() { return activeConversationId; },
    get isStreaming() { return isStreaming; },
    get searchQuery() { return searchQuery; },
    get filteredConversations() { return filteredConversations; },
    get pinnedConversations() { return pinnedConversations; },
    get unpinnedConversations() { return unpinnedConversations; },
    createConversation,
    setActiveConversation,
    addMessage,
    updateMessage,
    removeMessagesAfter,
    updateStreamingMessage,
    finalizeStreamingMessage,
    togglePin,
    deleteConversation,
    updateTitle,
    setSearchQuery,
    setIsStreaming,
  };
}

export const chatStore = createChatStore();
