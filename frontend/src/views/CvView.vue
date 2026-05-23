<template>
  <div class="container">
    <div class="page-badge"><span class="badge-dot"></span> Agent IA — CV & Lettre</div>
    <h1>Adapte ton CV &<br><span>ta lettre</span></h1>
    <p class="subtitle">Colle l'offre d'emploi, dépose tes documents — <strong>ton agent IA fait le reste.</strong></p>

    <div class="mode-toggle">
      <button :class="['mode-btn', { active: mode === 'adapt' }]" @click="mode = 'adapt'" :disabled="isLoading">
        Adapter
      </button>
      <button :class="['mode-btn', { active: mode === 'analyze' }]" @click="mode = 'analyze'" :disabled="isLoading">
        Analyser
      </button>
    </div>

    <label v-if="mode === 'adapt'" class="orchestrate-toggle">
      <input type="checkbox" v-model="withLinkedin" :disabled="isLoading" />
      <span>Générer aussi un post LinkedIn <em class="tag-orches">orchestration IA</em></span>
    </label>

    <form @submit.prevent="submit">
      <div class="field">
        <label>Offre d'emploi</label>
        <textarea
          v-model="jobOffer"
          rows="6"
          placeholder="Colle ici le texte de l'offre d'emploi…"
          :disabled="streaming"
        />
      </div>

      <div class="drop-grid">
        <div>
          <label>CV <span class="tag-required">REQUIS</span></label>
          <FileUpload v-model="cvFile" label="Ton CV (PDF)" icon="📄" :disabled="isLoading" />
        </div>
        <div>
          <label>Lettre <span class="tag-optional">OPTIONNEL</span></label>
          <FileUpload v-model="coverLetterFile" label="Ta lettre de motivation (PDF)" icon="✉️" :disabled="isLoading" />
        </div>
      </div>

      <button class="cta-btn" type="submit" :disabled="isLoading || !canSubmit">
        <template v-if="streaming">{{ mode === 'analyze' ? 'Analyse en cours…' : 'Adaptation en cours…' }}</template>
        <template v-else-if="linkedinStreaming">Génération du post LinkedIn…</template>
        <template v-else>{{ mode === 'analyze' ? 'Analyser mes documents →' : 'Adapter mes documents →' }}</template>
      </button>
    </form>

    <p v-if="error" class="error-msg">{{ error }}</p>

    <AnalysisCard v-if="mode === 'analyze'" :content="result" :streaming="streaming" />
    <ResultCard v-else :content="result" :streaming="streaming" />

    <div v-if="linkedinResult || linkedinStreaming" class="linkedin-section">
      <div class="linkedin-section-header">
        <span class="linkedin-badge">Post LinkedIn généré par orchestration IA</span>
      </div>
      <PostResult :content="linkedinResult" :streaming="linkedinStreaming" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { streamCv } from '../services/api'
import FileUpload from '../components/FileUpload.vue'
import ResultCard from '../components/ResultCard.vue'
import AnalysisCard from '../components/AnalysisCard.vue'
import PostResult from '../components/PostResult.vue'

const jobOffer = ref('')
const cvFile = ref(null)
const coverLetterFile = ref(null)
const result = ref('')
const streaming = ref(false)
const error = ref('')
const mode = ref('adapt')
const withLinkedin = ref(false)
const linkedinResult = ref('')
const linkedinStreaming = ref(false)

const canSubmit = computed(() => jobOffer.value.trim().length >= 20 && cvFile.value !== null)
const isLoading = computed(() => streaming.value || linkedinStreaming.value)

const effectiveMode = computed(() => {
  if (mode.value === 'adapt' && withLinkedin.value) return 'orchestrate'
  return mode.value
})

async function submit() {
  if (!canSubmit.value) return
  error.value = ''
  result.value = ''
  linkedinResult.value = ''
  linkedinStreaming.value = false
  streaming.value = true

  let linkedinPhase = false

  await streamCv({
    job_offer: jobOffer.value,
    cv: cvFile.value,
    cover_letter: coverLetterFile.value,
    mode: effectiveMode.value,
    onChunk: (text) => {
      if (linkedinPhase) linkedinResult.value += text
      else result.value += text
    },
    onPhaseChange: () => {
      linkedinPhase = true
      streaming.value = false
      linkedinStreaming.value = true
    },
    onDone: () => {
      streaming.value = false
      linkedinStreaming.value = false
    },
    onError: (err) => {
      error.value = typeof err === 'string' ? err : (err?.job_offer?.[0] || err?.cv?.[0] || 'Une erreur est survenue.')
      streaming.value = false
      linkedinStreaming.value = false
    },
  })
}
</script>

<style scoped>
.container {
  max-width: 780px;
  margin: 0 auto;
  padding: 50px 40px;
}

.page-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: rgba(0,229,255,0.08);
  border: 1px solid rgba(0,229,255,0.2);
  border-radius: 100px;
  padding: 5px 13px;
  font-size: 11px;
  font-weight: 600;
  color: var(--cyan);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  margin-bottom: 20px;
}
.badge-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--cyan);
  animation: pulse 2s infinite;
}
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.3} }

h1 {
  font-family: var(--fh);
  font-size: clamp(28px, 4vw, 44px);
  font-weight: 800;
  line-height: 1.15;
  letter-spacing: -0.5px;
  margin-bottom: 10px;
  color: #fff;
}
h1 span {
  background: linear-gradient(135deg, var(--cyan), var(--violet));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.subtitle {
  color: var(--text-muted);
  font-size: 15px;
  font-weight: 300;
  line-height: 1.6;
  margin-bottom: 32px;
}
.subtitle strong { color: #C5CEDE; font-weight: 500; }

.mode-toggle {
  display: inline-flex;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 4px;
  gap: 4px;
  margin-bottom: 28px;
}

.mode-btn {
  background: transparent;
  border: none;
  border-radius: 9px;
  color: var(--text-muted);
  font-family: var(--fb);
  font-size: 13px;
  font-weight: 600;
  padding: 8px 20px;
  cursor: pointer;
  transition: all 0.2s;
}
.mode-btn:hover:not(:disabled):not(.active) { color: var(--text); }
.mode-btn.active {
  background: linear-gradient(135deg, rgba(0,200,224,0.2), rgba(124,58,237,0.2));
  color: var(--cyan);
  border: 1px solid rgba(0,200,224,0.3);
}
.mode-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.field { margin-bottom: 24px; }

label {
  display: block;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: #7B85A0;
  margin-bottom: 9px;
}
.tag-required { color: var(--pink); font-size: 10px; letter-spacing: 0.06em; font-weight: 700; margin-left: 4px; }
.tag-optional { color: #6B7590; font-size: 10px; letter-spacing: 0.06em; font-weight: 600; margin-left: 4px; }

textarea {
  width: 100%;
  background: var(--card);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 14px;
  color: #E8EEF8;
  font-family: var(--fb);
  font-size: 14px;
  font-weight: 300;
  line-height: 1.7;
  padding: 16px 18px;
  resize: none;
  transition: border-color 0.2s, box-shadow 0.2s;
}
textarea::placeholder { color: rgba(139,149,176,0.5); }
textarea:focus {
  outline: none;
  border-color: rgba(0,229,255,0.45);
  box-shadow: 0 0 0 3px rgba(0,229,255,0.07);
}

.drop-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin-bottom: 24px;
}

.cta-btn {
  width: 100%;
  background: linear-gradient(135deg, #00C8E0, #7C3AED);
  border: none;
  border-radius: 14px;
  color: #fff;
  font-family: var(--fh);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.03em;
  padding: 18px;
  cursor: pointer;
  transition: all 0.25s;
  box-shadow: 0 4px 24px rgba(0,200,224,0.18);
}
.cta-btn:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 14px 40px rgba(0,200,224,0.35); filter: brightness(1.1); }
.cta-btn:active { transform: translateY(0); }
.cta-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.error-msg {
  margin-top: 1rem;
  color: #F87171;
  font-size: 0.9rem;
}

.orchestrate-toggle {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 24px;
  cursor: pointer;
  color: var(--text-muted);
  font-size: 13px;
  font-weight: 500;
  user-select: none;
}
.orchestrate-toggle input[type="checkbox"] {
  accent-color: var(--violet);
  width: 15px;
  height: 15px;
  cursor: pointer;
}
.orchestrate-toggle:has(input:disabled) { opacity: 0.5; cursor: not-allowed; }

.tag-orches {
  font-style: normal;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.07em;
  text-transform: uppercase;
  color: var(--violet);
  background: rgba(124,58,237,0.12);
  border: 1px solid rgba(124,58,237,0.3);
  border-radius: 6px;
  padding: 2px 7px;
  margin-left: 4px;
}

.linkedin-section {
  margin-top: 12px;
}
.linkedin-section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
.linkedin-badge {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.07em;
  text-transform: uppercase;
  color: var(--violet);
  opacity: 0.8;
}

@media (max-width: 620px) {
  .container { padding: 36px 18px; }
  .drop-grid { grid-template-columns: 1fr; }
}
</style>
