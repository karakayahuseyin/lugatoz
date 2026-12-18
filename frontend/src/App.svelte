<script>
  import { onMount, onDestroy } from 'svelte';
  import { gameState, updateGameState, resetGameState, setError } from './stores/gameStore';
  import { socketManager } from './utils/socket';
  import { getGuestSeenQuestions, setGuestSeenForTopic } from './utils/guestSeen';
  import { notifications } from './stores/notificationStore';
  import { userStore } from './stores/userStore';

  import Home from './components/Home.svelte';
  import RoomSelection from './components/RoomSelection.svelte';
  import Lobby from './components/Lobby.svelte';
  import SubmitFake from './components/SubmitFake.svelte';
  import Voting from './components/Voting.svelte';
  import Results from './components/Results.svelte';
  import FinalTest from './components/FinalTest.svelte';
  import GameOver from './components/GameOver.svelte';
  import Admin from './components/Admin.svelte';
  import Notification from './components/Notification.svelte';

  let socket;
  let currentRoute = 'game'; // 'game' or 'admin'
  let playerName = '';
  let selectedGrade = null;
  let selectedTheme = null;
  let showRoomSelection = false;
  let showHostKickModal = false;

  $: activeGamePhases = ['submitting_fake', 'voting', 'showing_results', 'final_test', 'game_over'];
  $: canShowMidgameKick =
    currentRoute === 'game' &&
    $gameState.isHost &&
    activeGamePhases.includes($gameState.phase) &&
    $gameState.players.some((p) => p.socket_id !== $gameState.playerId);

  function checkRoute() {
    const hash = window.location.hash;
    currentRoute = hash === '#admin' ? 'admin' : 'game';
    if (currentRoute === 'game' && !socket) {
      setupSocket();
    }
  }

  function setupSocket() {
    if (socket) return;
    socket = socketManager.connect();

    socket.on('connect', () => {
      const storedUser = localStorage.getItem('lugatoz_user');
      if (storedUser) {
        try {
          const userData = JSON.parse(storedUser);
          if (userData && userData.userId) {
            socket.emit('login_user', { user_id: userData.userId });
          }
        } catch (e) {
          // Invalid stored data
        }
      }
    });

    socket.on('login_success', (data) => {
      userStore.login(data.user_id, data.username, data.needs_name, data.class_label);
      if (!data.needs_name) {
        playerName = data.username;
      }
    });

    socket.on('login_error', () => {
      // Stored student code no longer exists (e.g., deleted by admin) -> clear stale session
      const storedUser = localStorage.getItem('lugatoz_user');
      if (storedUser && $userStore.isLoggedIn) {
        userStore.logout();
        showRoomSelection = false;
      }
    });

    socket.on('player_joined', (data) => {
      const me = data.room_state.players.find((p) => p.socket_id === socket.id);
      updateGameState({
        players: data.room_state.players,
        playerId: socket.id,
        roomCode: data.room_state.room_code,
        roomName: data.room_state.room_name || null,
        roomGroup: data.room_state.room_group || null,
        roomIcon: data.room_state.room_icon || null,
        topic: data.room_state.topic,
        selectedGrade: data.room_state.grade,
        selectedTheme: data.room_state.theme,
        isHost: me ? me.is_host : false
      });

      if (data.player.socket_id === socket.id) {
        showRoomSelection = false;
        updateGameState({
          phase: 'lobby',
          isHost: data.player.is_host
        });
      }
    });

    socket.on('player_left', (data) => {
      const me = data.room_state.players.find((p) => p.socket_id === socket.id);
      updateGameState({
        players: data.room_state.players,
        isHost: me ? me.is_host : false
      });
      if (data.kicked && data.player_name) {
        notifications.info(`${data.player_name} oyun yöneticisi tarafından masadan çıkarıldı.`);
      }
    });

    socket.on('kicked_from_room', (data) => {
      socketManager.clearRoomInfo();
      showRoomSelection = false;
      showHostKickModal = false;
      resetGameState();
      notifications.error(data.message || 'Oyun yöneticisi tarafından masadan çıkarıldınız.');
    });

    socket.on('room_topic_updated', (data) => {
      selectedGrade = data.room_state.grade;
      selectedTheme = data.room_state.theme;
      updateGameState({
        topic: data.room_state.topic,
        selectedGrade: data.room_state.grade,
        selectedTheme: data.room_state.theme
      });
      if (data.room_state.topic?.label) {
        notifications.info(`Konu güncellendi: ${data.room_state.topic.label}`);
      }
    });

    socket.on('game_started', (data) => {
      updateGameState({
        phase: 'submitting_fake',
        currentRound: data.room_state.current_round,
        maxRounds: data.room_state.max_rounds,
        topic: data.room_state.topic,
        currentQuestion: data.question,
        submittedAnswer: false,
        votedAnswer: false,
        results: null,
        finalQuestions: [],
        finalConcepts: [],
        finalProgress: null
      });
    });

    socket.on('submission_progress', () => {});

    socket.on('voting_phase', (data) => {
      updateGameState({
        phase: 'voting',
        options: data.options,
        votedAnswer: false
      });
    });

    socket.on('voting_progress', () => {});

    socket.on('round_results', (data) => {
      updateGameState({
        phase: 'showing_results',
        results: data,
        leaderboard: data.leaderboard
      });
    });

    socket.on('new_round', (data) => {
      updateGameState({
        phase: 'submitting_fake',
        currentRound: data.room_state.current_round,
        maxRounds: data.room_state.max_rounds,
        topic: data.room_state.topic,
        currentQuestion: data.question,
        submittedAnswer: false,
        votedAnswer: false,
        results: null
      });
    });

    socket.on('final_test_phase', (data) => {
      updateGameState({
        phase: 'final_test',
        finalQuestions: data.questions || [],
        finalConcepts: data.concepts || [],
        finalTestDuration: data.duration || 120,
        finalProgress: null,
        topic: data.topic || $gameState.topic
      });
    });

    socket.on('final_test_progress', (data) => {
      updateGameState({ finalProgress: data });
    });

    socket.on('game_over', (data) => {
      updateGameState({
        phase: 'game_over',
        leaderboard: data.leaderboard,
        players: data.players,
        topic: data.topic || $gameState.topic,
        results: data
      });
    });

    socket.on('room_ready_for_new_game', (data) => {
      const me = data.room_state.players.find((p) => p.socket_id === socket.id);
      updateGameState({
        phase: 'lobby',
        players: data.room_state.players,
        topic: data.room_state.topic,
        selectedGrade: data.room_state.grade,
        selectedTheme: data.room_state.theme,
        isHost: me ? me.is_host : false,
        currentRound: 0,
        submittedAnswer: false,
        votedAnswer: false,
        results: null,
        finalQuestions: [],
        finalConcepts: [],
        finalProgress: null
      });
      notifications.success(data.message);
    });

    socket.on('returned_to_lobby', (data) => {
      const me = data.room_state.players.find((p) => p.socket_id === socket.id);
      updateGameState({
        phase: 'lobby',
        players: data.room_state.players,
        topic: data.room_state.topic,
        selectedGrade: data.room_state.grade,
        selectedTheme: data.room_state.theme,
        isHost: me ? me.is_host : false,
        currentRound: 0,
        submittedAnswer: false,
        votedAnswer: false,
        results: null,
        finalQuestions: [],
        finalConcepts: [],
        finalProgress: null
      });
      notifications.success(data.message);
    });

    socket.on('game_restarted', (data) => {
      updateGameState({
        phase: 'submitting_fake',
        players: data.room_state.players,
        topic: data.room_state.topic,
        currentRound: 0,
        maxRounds: data.current_question.total_rounds,
        currentQuestion: data.current_question,
        submittedAnswer: false,
        votedAnswer: false,
        results: null,
        finalQuestions: [],
        finalConcepts: [],
        finalProgress: null
      });
      notifications.success(data.message);
    });

    socket.on('room_reset', (data) => {
      socketManager.clearRoomInfo();
      showRoomSelection = false;
      resetGameState();
      notifications.warning(data.message || 'Oda sıfırlandı.');
    });

    socket.on('guest_seen_updated', (data) => {
      if (data && data.topic_key) {
        setGuestSeenForTopic(data.topic_key, data.seen_question_ids || []);
      }
    });

    socket.on('error', (data) => {
      setError(data.message);
    });

    socket.on('name_taken', (data) => {
      notifications.error(data.message);
    });
  }

  function handlePageUnload() {
    if ($gameState.roomCode) {
      socketManager.emit('leave_room', {});
    }
  }

  onMount(() => {
    userStore.loadFromStorage();
    checkRoute();
    window.addEventListener('hashchange', checkRoute);
    window.addEventListener('beforeunload', handlePageUnload);
    window.addEventListener('pagehide', handlePageUnload);
  });

  onDestroy(() => {
    window.removeEventListener('hashchange', checkRoute);
    window.removeEventListener('beforeunload', handlePageUnload);
    window.removeEventListener('pagehide', handlePageUnload);
    if (socket) {
      socket.off('connect');
      socket.off('login_success');
      socket.off('login_error');
      socket.off('player_joined');
      socket.off('player_left');
      socket.off('kicked_from_room');
      socket.off('room_topic_updated');
      socket.off('game_started');
      socket.off('submission_progress');
      socket.off('voting_phase');
      socket.off('voting_progress');
      socket.off('round_results');
      socket.off('new_round');
      socket.off('final_test_phase');
      socket.off('final_test_progress');
      socket.off('game_over');
      socket.off('room_ready_for_new_game');
      socket.off('returned_to_lobby');
      socket.off('game_restarted');
      socket.off('room_reset');
      socket.off('guest_seen_updated');
      socket.off('error');
      socket.off('name_taken');
      socketManager.disconnect();
    }
  });

  function handleEntrySubmit({ name, grade, theme }) {
    playerName = name;
    selectedGrade = grade;
    selectedTheme = theme;
    updateGameState({
      playerName: name,
      selectedGrade: grade,
      selectedTheme: theme
    });
    showRoomSelection = true;
  }

  function handleBackToHome() {
    showRoomSelection = false;
  }

  function handleRoomSelect(roomCode) {
    socketManager.setRoomInfo(playerName, roomCode, selectedGrade, selectedTheme);

    socketManager.emit('join_game', {
      user_id: $userStore.userId,
      player_name: playerName,
      room_code: roomCode,
      grade: selectedGrade,
      theme: selectedTheme,
      guest_seen_questions: getGuestSeenQuestions()
    });
  }

  function kickPlayerMidgame(player) {
    if (!confirm(`"${player.name}" oyuncusunu oyundan atmak istediğinizden emin misiniz?`)) {
      return;
    }
    socketManager.emit('kick_player', {
      target_socket_id: player.socket_id
    });
  }

  function handleLeaveLobby() {
    showRoomSelection = true;
  }
</script>

<main>
  {#if $gameState.error}
    <div class="fixed top-4 right-4 bg-red-500 text-white px-6 py-4 rounded-lg shadow-lg z-50 animate-bounce max-w-md">
      {$gameState.error}
    </div>
  {/if}

  {#if currentRoute === 'admin'}
    <Admin />
  {:else if showRoomSelection}
    <RoomSelection
      {playerName}
      {selectedGrade}
      {selectedTheme}
      onRoomSelect={handleRoomSelect}
      onBack={handleBackToHome}
    />
  {:else if $gameState.phase === 'home'}
    <Home
      initialName={playerName}
      initialGrade={selectedGrade}
      initialTheme={selectedTheme}
      onEntrySubmit={handleEntrySubmit}
    />
  {:else if $gameState.phase === 'lobby'}
    <Lobby onLeave={handleLeaveLobby} />
  {:else if $gameState.phase === 'submitting_fake'}
    <SubmitFake />
  {:else if $gameState.phase === 'voting'}
    <Voting />
  {:else if $gameState.phase === 'showing_results'}
    <Results />
  {:else if $gameState.phase === 'final_test'}
    <FinalTest />
  {:else if $gameState.phase === 'game_over'}
    <GameOver />
  {/if}
  {#if canShowMidgameKick}
    <button
      type="button"
      on:click={() => showHostKickModal = true}
      class="fixed top-4 left-4 bg-white/95 hover:bg-white text-gray-800 border-2 border-cyan-400 px-3.5 py-2 rounded-full shadow-lg z-40 text-xs font-bold flex items-center gap-1.5"
    >
      <span>👑</span>
      <span>Oyuncu Yönet ({$gameState.players.length})</span>
    </button>
  {/if}

  {#if showHostKickModal && canShowMidgameKick}
    <!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
    <div
      class="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50"
      on:click={() => showHostKickModal = false}
      on:keydown={(e) => e.key === 'Escape' && (showHostKickModal = false)}
      role="dialog"
      aria-modal="true"
      tabindex="-1"
    >
      <!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
      <div
        class="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl"
        on:click|stopPropagation
        on:keydown|stopPropagation
        role="document"
      >
        <div class="flex justify-between items-center mb-4">
          <h3 class="text-xl font-bold text-gray-800">👑 Masadaki Oyuncular</h3>
          <button
            type="button"
            on:click={() => showHostKickModal = false}
            class="text-gray-500 hover:text-gray-800 font-bold text-xl px-2"
          >
            ✕
          </button>
        </div>

        <div class="space-y-2.5">
          {#each $gameState.players as player (player.socket_id)}
            <div class="flex items-center justify-between gap-3 p-3 rounded-xl bg-gray-50 border border-gray-200">
              <div>
                <span class="font-bold text-gray-800">{player.name}</span>
                {#if player.is_host}
                  <span class="ml-2 text-xs bg-cyan-100 text-cyan-800 px-2 py-0.5 rounded-full font-semibold">Yönetici</span>
                {/if}
              </div>
              {#if player.socket_id !== $gameState.playerId}
                <button
                  type="button"
                  on:click={() => kickPlayerMidgame(player)}
                  class="bg-red-500 hover:bg-red-600 text-white text-xs font-bold px-3 py-1.5 rounded-lg"
                >
                  Masadan At
                </button>
              {/if}
            </div>
          {/each}
        </div>
      </div>
    </div>
  {/if}
</main>

<!-- Notifications -->
{#each $notifications as notification (notification.id)}
  <Notification
    message={notification.message}
    type={notification.type}
    duration={notification.duration}
    onClose={() => notifications.remove(notification.id)}
  />
{/each}

<style>
  main {
    width: 100%;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
</style>
