import React, { useEffect, useMemo, useState } from 'react';
import RangeSelector from '../components/Rangeseletor';
import { useAuth } from '../context/AuthContext';
import { useNavigate } from 'react-router-dom';

const QUESTION_CONFIG = [
  { text: "How likely are you to add to a position after a 5–10% drop?", invert: true },
  { text: "How often do you check your portfolio?", invert: true },
  { text: "How uncomfortable do you feel when others profit while you are not invested?", invert: true },
  { text: "How likely are you to deviate from your plan when people around you are buying?", invert: true },
  { text: "How prone are you to making rushed, unplanned trades?", invert: true },
  { text: "How uncomfortable do you feel during volatile market conditions?", invert: false },
  { text: "I have a clearly defined trading plan.", invert: false },
  { text: "How regularly do you use stop-loss orders?", invert: false },
  { text: "How frequently do you trade?", invert: true },
  { text: "During major market downturns, what have you typically done?", invert: false },
];

const PRIMARY_OPTIONS = [
  { value: 'low', label: 'Low risk-inclined' },
  { value: 'moderate', label: 'Moderate risk-inclined' },
  { value: 'high', label: 'High risk-inclined' },
];

const toOutcome = (value, invert = false) => {
  const score = Math.max(0, Math.min(100, Number(value)));
  if (score <= 33) return invert ? 'green' : 'red';
  if (score <= 66) return 'yellow';
  return invert ? 'red' : 'green';
};

const computeAwareness = (greenCount, redCount) => {
  if (greenCount >= 6 && redCount <= 2) return 'low';
  if (greenCount >= 3 && greenCount <= 5 && redCount >= 2 && redCount <= 4) return 'medium';
  if (redCount >= 4 && greenCount <= 3) return 'high';
  return 'medium';
};

const TOTAL_PSYCH_QUESTIONS = 10;

const ProfileSection = () => {
  const navigate = useNavigate();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [persistedProfile, setPersistedProfile] = useState(null);
  const [answers, setAnswers] = useState({});
  const [primaryRiskProfile, setPrimaryRiskProfile] = useState(null);
  const { updateUserPreferences, user } = useAuth();
  const STORAGE_KEY = 'investmentProfile_v1';

  const totalSteps = TOTAL_PSYCH_QUESTIONS + 2; // 10 questions + primary selection + summary
  const stage =
    currentQuestionIndex < TOTAL_PSYCH_QUESTIONS
      ? 'psychological'
      : currentQuestionIndex === TOTAL_PSYCH_QUESTIONS
        ? 'primaryRiskSelection'
        : 'summary';
  const hasAnsweredCurrent =
    stage === 'psychological'
      ? answers[currentQuestionIndex] !== undefined
      : stage === 'primaryRiskSelection'
        ? !!primaryRiskProfile
        : true;

  const handleRangeChange = (value) => {
    setAnswers(prev => ({
      ...prev,
      [currentQuestionIndex]: Number(value)
    }));
  };

  const handleNext = () => {
    if (stage === 'psychological') {
      setCurrentQuestionIndex(prev => prev + 1);
      return;
    }
    if (stage === 'primaryRiskSelection') {
      if (!primaryRiskProfile) return;
      setCurrentQuestionIndex(prev => prev + 1);
      return;
    }
    if (stage === 'summary') {
      handleFinish();
    }
  };

  const handlePrevious = () => {
    if (stage === 'summary') {
      setCurrentQuestionIndex(TOTAL_PSYCH_QUESTIONS);
      return;
    }
    if (currentQuestionIndex > 0) {
      setCurrentQuestionIndex(step => step - 1);
    }
  };

  const allPsychAnswered = QUESTION_CONFIG.every((_, idx) => answers[idx] !== undefined);

  const awarenessSummary = useMemo(() => {
    if (!allPsychAnswered) {
      if (persistedProfile?.riskAwareness) {
        return {
          ...persistedProfile.riskAwareness,
          ready: true,
        };
      }
      return {
        perQuestionOutcomes: {},
        greenCount: 0,
        redCount: 0,
        level: null,
        ready: false,
      };
    }

    const perQuestionOutcomes = {};
    let greenCount = 0;
    let redCount = 0;

    QUESTION_CONFIG.forEach((q, idx) => {
      const outcome = toOutcome(answers[idx], q.invert);
      perQuestionOutcomes[idx + 1] = outcome; // 1-based keys
      if (outcome === 'green') greenCount += 1;
      if (outcome === 'red') redCount += 1;
    });

    const level = computeAwareness(greenCount, redCount);

    return {
      perQuestionOutcomes,
      greenCount,
      redCount,
      level,
      ready: true,
    };
  }, [answers, allPsychAnswered, persistedProfile]);

  // Derive simple behavioral flags for informational copy only; no scoring or reclassification.
  const behavioralFlags = useMemo(() => {
    if (persistedProfile?.behavioralFlags && !allPsychAnswered) {
      return persistedProfile.behavioralFlags;
    }
    if (!allPsychAnswered) {
      return {};
    }
    return {
      fomo_flag: toOutcome(answers[2], true) === 'red' || toOutcome(answers[3], true) === 'red',
      impulsive_flag: toOutcome(answers[4], true) === 'red',
      overactive_flag: toOutcome(answers[1], true) === 'red' || toOutcome(answers[8], true) === 'red',
      low_plan_flag: toOutcome(answers[6], false) === 'red',
      low_risk_control_flag: toOutcome(answers[7], false) === 'red',
    };
  }, [answers, allPsychAnswered, persistedProfile]);

  // Determine mismatch severity between selected profile and behavioral awareness; informational only.
  // Mild covers adjacent differences; moderate covers adjacent differences with supporting signals; strong covers opposing ends.
  const discrepancySeverity = useMemo(() => {
    if (!primaryRiskProfile || !awarenessSummary.level) return 'none';
    const higherRiskSignals = behavioralFlags.fomo_flag || behavioralFlags.impulsive_flag || behavioralFlags.overactive_flag;

    if (primaryRiskProfile === 'low' && awarenessSummary.level === 'high') return 'strong';
    if (primaryRiskProfile === 'high' && awarenessSummary.level === 'low') return 'strong';

    if (primaryRiskProfile === 'low' && awarenessSummary.level === 'medium') {
      return higherRiskSignals ? 'moderate' : 'mild';
    }
    if (primaryRiskProfile === 'high' && awarenessSummary.level === 'medium') {
      return higherRiskSignals ? 'mild' : 'moderate';
    }
    if (primaryRiskProfile === 'medium' && (awarenessSummary.level === 'low' || awarenessSummary.level === 'high')) {
      return 'mild';
    }
    return 'none';
  }, [primaryRiskProfile, awarenessSummary.level, behavioralFlags]);

  // Derive informational-only notice text for misalignment between selected profile and behavioral awareness.
  // The notice is descriptive and does not alter the user-selected primary risk profile.
  const awarenessNotice = useMemo(() => {
    if (!primaryRiskProfile || !awarenessSummary.level || discrepancySeverity === 'none') return null;
    if (discrepancySeverity === 'strong') {
      return "Some of your responses suggest a higher tolerance for market volatility than your selected risk approach. This information is provided to support self-awareness only and does not change your selected primary risk profile.";
    }
    if (discrepancySeverity === 'moderate') {
      return "Your responses suggest behavioral patterns that may not fully align with your selected risk approach, particularly in relation to market volatility. This information is provided for awareness only.";
    }
    return "Some of your responses indicate behavioral tendencies that differ slightly from your selected risk approach. This note is provided for awareness only and does not affect your selected profile.";
  }, [primaryRiskProfile, awarenessSummary.level, discrepancySeverity]);

  const handleFinish = async () => {
    if (!allPsychAnswered || !primaryRiskProfile) return;

    setIsSubmitting(true);
    const profileData = {
      primaryRiskProfile,
      behavioralFlags,
      riskAwareness: {
        level: awarenessSummary.level,
        greenCount: awarenessSummary.greenCount,
        redCount: awarenessSummary.redCount,
        perQuestionOutcomes: awarenessSummary.perQuestionOutcomes,
        discrepancy,
      },
    };
    const payload = {
      ...(user?.preferences || {}),
      investmentProfile: profileData,
    };

    try {
      await updateUserPreferences(payload);
      // Persist a local copy so the user doesn't need to re-complete if they revisit.
      localStorage.setItem(STORAGE_KEY, JSON.stringify(profileData));
      navigate('/dashboard');
    } catch (error) {
      console.error('Error saving profile payload:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  // On mount, load any persisted profile (backend via user preferences or localStorage) to prefill summary.
  useEffect(() => {
    const fromUser = user?.preferences?.investmentProfile;
    if (fromUser) {
      setPersistedProfile(fromUser);
      setPrimaryRiskProfile(fromUser.primaryRiskProfile || null);
      setCurrentQuestionIndex(TOTAL_PSYCH_QUESTIONS + 1);
      return;
    }
    try {
      const cached = localStorage.getItem(STORAGE_KEY);
      if (cached) {
        const parsed = JSON.parse(cached);
        setPersistedProfile(parsed);
        setPrimaryRiskProfile(parsed.primaryRiskProfile || null);
        setCurrentQuestionIndex(TOTAL_PSYCH_QUESTIONS + 1);
      }
    } catch (e) {
      console.error('Failed to load cached investment profile:', e);
    }
  }, [user]);

  const progressPercent = ((Math.min(currentQuestionIndex, totalSteps - 1) + 1) / totalSteps) * 100;

  return (
    <div className="min-h-screen bg-background py-8 px-4 mt-10 flex flex-col items-center">
      <h1 className="font-bold text-center mb-2">Investment Profile Assessment</h1>
      <span className="mb-8 text-center">
        Complete your psychological prompts and select your primary risk profile.
      </span>

      {stage !== 'summary' && (
        <div className="text-center mb-6 w-full max-w-2xl">
          <div className="w-full h-2 bg-muted/30 rounded-full overflow-hidden mb-2">
            <div
              className="h-full bg-gradient-to-r from-blue-900 to-blue-600 rounded-full transition-all duration-300 ease-out"
              style={{ width: `${progressPercent}%` }}
            ></div>
          </div>
          <span className="text-primary text-sm font-medium">
            Step {currentQuestionIndex + 1} of {totalSteps}
          </span>
        </div>
      )}

      {stage === 'psychological' && (
        <div className="w-full max-w-3xl mb-8">
          <div className="mb-2 text-center">
            <h2 className="text-lg font-semibold text-foreground">Psychological Assessment</h2>
          </div>
          <RangeSelector
            key={currentQuestionIndex}
            question={QUESTION_CONFIG[currentQuestionIndex].text}
            onChange={handleRangeChange}
          />
          <p className="text-xs text-muted-foreground mt-2 text-center">
            Answer sequentially; all questions carry equal importance.
          </p>
        </div>
      )}

      {stage === 'primaryRiskSelection' && (
        <div className="w-full max-w-3xl mb-8 bg-card/70 border border-border rounded-xl p-4">
          <div className="mb-4">
            <h2 className="text-xl font-semibold text-foreground">Select Your Primary Risk Profile</h2>
            <p className="text-sm text-muted-foreground">
              This selection defines your main investment risk approach.
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-1">
            {PRIMARY_OPTIONS.map(opt => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setPrimaryRiskProfile(opt.value)}
                className={`w-full text-left rounded-lg border px-4 py-3 transition focus:outline-none ${
                  primaryRiskProfile === opt.value
                    ? 'border-primary bg-primary/10 shadow-sm'
                    : 'border-border hover:border-primary/60'
                }`}
              >
                <div className="font-semibold text-foreground">{opt.label}</div>
                <div className="text-xs text-muted-foreground mt-1">Explicit selection required.</div>
              </button>
            ))}
          </div>
        </div>
      )}

      {stage === 'summary' && (
        <div className="w-full max-w-3xl mb-8 bg-card/70 border border-border rounded-xl p-4">
          <h2 className="text-xl font-semibold text-foreground mb-2">Summary</h2>
          <p className="text-sm text-muted-foreground mb-4">
            Review your selections before saving. Labels are informational only.
          </p>
          <div className="flex flex-col gap-3">
            <div className="rounded-lg border border-border px-3 py-2">
              <div className="text-xs uppercase text-muted-foreground">Primary risk profile</div>
              <div className="text-sm font-semibold text-foreground">
                {primaryRiskProfile
                  ? PRIMARY_OPTIONS.find(o => o.value === primaryRiskProfile)?.label
                  : 'Not selected'}
              </div>
            </div>
            <div className="rounded-lg border border-border px-3 py-2">
              <div className="text-xs uppercase text-muted-foreground">Behavioral awareness</div>
              <div className="text-sm font-semibold text-foreground capitalize">
                {awarenessSummary.level || '—'}
              </div>
              <div className="text-xs text-muted-foreground">
                Behavioral indicators observed · Green: {awarenessSummary.greenCount} · Red: {awarenessSummary.redCount}
              </div>
              {awarenessNotice && (
                <div
                  className={`mt-3 rounded-lg border px-3 py-2 text-xs leading-relaxed flex gap-2 items-start ${
                    discrepancySeverity === 'strong'
                      ? 'border-primary/70 bg-primary/10 text-foreground'
                      : discrepancySeverity === 'moderate'
                        ? 'border-primary/60 bg-primary/5 text-foreground'
                        : 'border-border/70 bg-muted/30 text-foreground/90'
                  }`}
                >
                  <span aria-hidden="true">ℹ️</span>
                  <span>{awarenessNotice}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <div className="flex gap-4 justify-center items-center w-full max-w-md">
        <button
          className="w-full sm:w-auto min-w-[140px] px-6 py-3 bg-background/80 hover:bg-background text-muted-foreground hover:text-foreground border border-border rounded-xl font-semibold transition-all duration-300 disabled:opacity-50 disabled:cursor-not-allowed"
          onClick={handlePrevious}
          disabled={currentQuestionIndex === 0}
        >
          ← Previous
        </button>

        {stage === 'summary' ? (
          <button
            className="w-full sm:w-auto min-w-[140px] px-6 py-3 bg-gradient-to-r from-green-500 to-emerald-600 hover:shadow-lg hover:shadow-green-500/30 text-white rounded-xl font-semibold transition-all duration-300 hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
            disabled={!allPsychAnswered || !primaryRiskProfile || isSubmitting}
            onClick={handleFinish}
          >
            {isSubmitting ? 'Saving...' : 'Submit'}
          </button>
        ) : (
          <button
            className="w-full sm:w-auto min-w-[140px] px-6 py-3 bg-primary hover:shadow-lg hover:shadow-primary/30 text-primary-foreground rounded-xl font-semibold transition-all duration-300 hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
            onClick={handleNext}
            disabled={!hasAnsweredCurrent}
          >
            Next →
          </button>
        )}
      </div>
    </div>
  );
};

export default ProfileSection;
