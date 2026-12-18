<script>
  import { onMount, onDestroy } from 'svelte';
  import { gameState, updateGameState } from '../stores/gameStore';
  import { socketManager } from '../utils/socket';
  import { notifications } from '../stores/notificationStore';
  import { getSectionEmoji } from '../utils/curriculum';
  import Timer from './Timer.svelte';

  let fakeAnswer = '';
  let timer;
  let answerInput;

  function submitFakeAnswer() {
    if ($gameState.submittedAnswer) return;
    if (!fakeAnswer.trim()) {
      notifications.warning('Lütfen bir cevap girin!');
      return;
    }

    socketManager.emit('submit_fake_answer', {
      answer: fakeAnswer.trim()
    });
  }

  function handleKeydown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      submitFakeAnswer();
    }
  }

  function handleTimeout() {
    if (fakeAnswer.trim()) {
      submitFakeAnswer();
    } else {
      notifications.error('Süre doldu! Cevap girmediniz, -100 puan cezası aldınız.');
      socketManager.emit('submit_fake_answer', {
        answer: ''
      });
      updateGameState({ submittedAnswer: true });
    }
  }

  function handleFakeSubmitted(data) {
    if (data.success) {
      if (timer) timer.stop();
      updateGameState({ submittedAnswer: true });
    }
  }

  function handleAnswerRejected(data) {
    if (data.reason === 'profanity') {
      notifications.error(data.message || 'Uygunsuz ifade kullanılamaz! Lütfen farklı bir cevap yazın.');
      fakeAnswer = '';
    } else if (data.reason === 'correct_answer') {
      notifications.info(data.message || 'Bu yanıt şıklara zaten eklendi! Farklı bir yanıt deneyin.');
      fakeAnswer = '';
    } else if (data.reason === 'unacceptable_answer') {
      notifications.warning(data.message || 'Bu yanıt kabul edilmiyor! Farklı bir yanıt deneyin.');
      fakeAnswer = '';
    } else if (data.reason === 'duplicate_answer') {
      notifications.info(data.message || 'Bu yanıt zaten başka bir oyuncu tarafından girildi! Farklı bir yanıt deneyin.');
      fakeAnswer = '';
    }
  }

  onMount(() => {
    socketManager.on('fake_answer_submitted', handleFakeSubmitted);
    socketManager.on('answer_rejected', handleAnswerRejected);
    if (answerInput) answerInput.focus();
  });

  onDestroy(() => {
    socketManager.off('fake_answer_submitted', handleFakeSubmitted);
    socketManager.off('answer_rejected', handleAnswerRejected);
  });
</script>

<div class="card max-w-3xl w-full">
  <div class="mb-6">
    {#if $gameState.topic}
      <div class="text-center mb-3">
        <span class="inline-block text-xs font-bold bg-cyan-100 text-cyan-800 px-3 py-1 rounded-full">
          {getSectionEmoji($gameState.topic.grade)} {$gameState.topic.label}
        </span>
      </div>
    {/if}

    <div class="flex justify-between items-center mb-4">
      <span class="bg-primary text-white px-4 py-2 rounded-full font-semibold">
        Soru {$gameState.currentRound + 1} / {$gameState.maxRounds}
      </span>
      {#if !$gameState.submittedAnswer}
        <Timer bind:this={timer} duration={20} onTimeout={handleTimeout} />
      {:else}
        <span class="text-gray-600">
          {$gameState.players.length} Oyuncu
        </span>
      {/if}
    </div>

    <div class="bg-gradient-to-r from-cyan-100 to-lime-100 p-6 rounded-xl border-2 border-cyan-300 mb-6">
      <p class="text-2xl font-semibold text-gray-800 text-center">
        {$gameState.currentQuestion?.text}
      </p>
    </div>
  </div>

  {#if !$gameState.submittedAnswer}
    <div class="space-y-4">
      <div>
        <label for="fake-answer-input" class="block text-sm font-medium text-gray-700 mb-2">
          <span class="text-red-500 font-bold">Yanlış</span> ama <span class="text-cyan-500 font-bold">inandırıcı</span> bir cevap girin!
        </label>
        <p class="text-xs text-gray-500 mb-3">
          Diğer oyuncuları aldatmaya çalışın! Yanlış cevabınızı seçen her oyuncu için +500 puan kazanırsınız.
        </p>
        <textarea
          id="fake-answer-input"
          bind:this={answerInput}
          bind:value={fakeAnswer}
          on:keydown={handleKeydown}
          placeholder="Yanlış cevabınızı buraya yazın... (Enter ile gönder)"
          class="input min-h-[100px] resize-none"
          maxlength="200"
        ></textarea>
        <div class="flex justify-between items-center mt-1 text-xs text-gray-400">
          <span>Enter ile gönderebilirsiniz</span>
          <span>{fakeAnswer.length} / 200</span>
        </div>
      </div>

      <button
        on:click={submitFakeAnswer}
        class="btn btn-primary w-full text-xl py-4"
      >
        Cevabı Gönder
      </button>
    </div>
  {:else}
    <div class="bg-green-50 border-2 border-cyan-300 rounded-xl p-8 text-center">
      <div class="text-6xl mb-4">✓</div>
      <h3 class="text-2xl font-bold text-cyan-800 mb-2">Cevabınız Gönderildi!</h3>
      <p class="text-cyan-700">
        Diğer oyuncuların cevaplarını bekliyoruz...
      </p>
      <div class="mt-4">
        <div class="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-cyan-700"></div>
      </div>
    </div>
  {/if}

  <div class="mt-6 pt-6 border-t border-gray-200">
    <h4 class="font-semibold text-gray-700 mb-3">İpucu:</h4>
    <p class="text-sm text-gray-600">
      En iyi yanlış cevaplar gerçek gibi görünür! Çok açık yanlış cevaplar kimseyi aldatmaz.
      Doğru cevap ve kabul edilmeyen yanıtlar sisteme girilemez.
    </p>
  </div>
</div>
