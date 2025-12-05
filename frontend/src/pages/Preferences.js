import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import QuestionCard from '../components/QuestionCard';
import { apiService } from '../services/api';

const Preferences = () => {
  const navigate = useNavigate();
  const { user, updateUserPreferences } = useAuth();
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [answers, setAnswers] = useState({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isEditing, setIsEditing] = useState(false);

  const [questions, setQuestions] = useState([
    {
      id: 1,
      question: "How would you describe your knowledge of investing?",
      options: [
        "I'm a beginner, I have very little knowledge",
        "I'm at an intermediate level",
        "I understand concepts like technical analysis",
        "I've been investing for a long time, I'm experienced"
      ],
      category: "knowledge_level"
    },
    {
      id: 2,
      question: "What are your reasons for investing? (Select more than one if applicable)",
      options: [
        "To generate passive income",
        "For future large expenses (house, car, etc.)",
        "For retirement",
        "To try new things",
        "To learn and have fun"
      ],
      category: "investment_motivation",
      multiple: true
    },
    {
      id: 3,
      question: "What portion of your monthly income is usually available for investment?",
      options: [
        "Less than 5%",
        "Between 5% and 15%",
        "Between 15% and 30%",
        "More than 30%"
      ],
      category: "income_balance"
    },
    {
      id: 4,
      question: "How long can you leave your money invested without needing it?",
      options: [
        "1-2 years",
        "3 years",
        "4-5 years",
        "5+ years",
        "7+ years"
      ],
      category: "investment_horizon"
    },
    {
      id: 5,
      question: "What does 'risk' mean to you?",
      options: [
        "Something I cannot afford to lose",
        "Uncertainty but also potential gain",
        "Manageable fluctuations",
        "There's always some risk where there's opportunity"
      ],
      category: "risk_perception"
    },
    {
      id: 6,
      question: "Which of the following causes you the most stress when investing?",
      options: [
        "Not knowing what to do when the market drops",
        "Investing without having enough information",
        "Not knowing who to trust when friends and media say different things",
        "Fear of losing money",
        "I don't get stressed, I stay calm while investing"
      ],
      category: "stress_response"
    },
    {
      id: 7,
      question: "How do you usually make investment decisions?",
      options: [
        "I do detailed research before investing",
        "I follow expert opinions or social media",
        "I go with my gut instincts",
        "I ask friends or community groups",
        "I haven't developed a method yet / haven't invested before"
      ],
      category: "decision_method"
    },
    {
      id: 8,
      question: "You see a headline: 'Bitcoin could drop 40% in two weeks'. What is your reaction?",
      options: [
        "I would sell immediately",
        "I'd panic but wouldn't know what to do",
        "I would check the source and decide accordingly",
        "I wouldn't be affected by this kind of news"
      ],
      category: "emotional_reaction"
    },
    {
      id: 9,
      question: "Which of the following best describes your investment style?",
      options: [
        "I avoid taking risks",
        "I can handle some risk, but nothing extreme",
        "I'm drawn to high-risk, high-reward opportunities",
        "I often follow my instincts",
        "I plan and execute with discipline"
      ],
      category: "investment_personality"
    },
    {
      id: 10,
      question: "Which assets are you most interested in? (Select up to 8 from any category)",
      options: [
      ], // Will be set dynamically from database
      category: "asset_preference",
      multiple: true,
      maxSelections: 8,
      minSelections: 1
    }
  ]);

  const handleAnswer = (questionId, answer) => {
    setAnswers(prev => ({
      ...prev,
      [questionId]: answer
    }));
  };

  const handleNext = () => {
    if (currentQuestionIndex < questions.length - 1) {
      setCurrentQuestionIndex(prev => prev + 1);
    }
  };

  const handlePrevious = () => {
    if (currentQuestionIndex > 0) {
      setCurrentQuestionIndex(prev => prev - 1);
    }
  };

  const calculateScores = (answers) => {
    // Step 1: Define risk score mapping for each question option
    const riskScoreMap = {
      1: [1, 2, 3, 4], // Knowledge
      2: [1, 2, 2, 3, 3], // Motivation
      3: [1, 2, 3, 4], // Income
      4: [1, 2, 3, 4, 5], // Duration
      5: [1, 2, 3, 4], // Risk meaning
      6: [1, 2, 3, 2, 4], // Stress response (nuanced)
      7: [4, 3, 2, 3, 2], // Decision
      8: [1, 1, 3, 4], // Market reaction
      9: [1, 2, 4, 3, 3], // Style
    };
    // Step 2: Define adjusted weights for key questions
    const weights = {
      1: 1.5,  // Knowledge
      2: 0.75, // Motivation (adjusted)
      3: 1,    // Income
      4: 1.5,  // Duration
      5: 1,    // Risk meaning
      6: 1.25, // Stress response (adjusted)
      7: 0.75, // Decision style (adjusted)
      8: 2,    // Market reaction
      9: 1,    // Style
    };
    // Step 3: Define risk profiles in a data structure
    const riskProfiles = [
      { label: "Defensive: \"I care most about protecting what I have.\"", min: 1, max: 1.8, description: "You prefer stability and capital protection - even if that means your returns are small. Crypto's ups and downs can be stressful, so safety is your priority." },
      { label: "Conservative: \"Slow and steady wins the race.\"", min: 1.81, max: 2.4, description: "You're open to investing in crypto, but want to avoid surprises. You value control, consistency, and making informed decisions - even if growth is limited." },
      { label: "Moderate: \"Growth is important, but I still want a safety net.\"", min: 2.41, max: 2.9, description: "You're okay with some risk, especially if there's a balance between protection and opportunity. You're likely to do your research and stay calm in uncertain markets." },
      { label: "Balanced: \"I expect ups and downs - as long as it grows overall.\"", min: 2.91, max: 3.4, description: "You understand that volatility is part of crypto, and you can ride it out. You want meaningful growth, but you're still mindful about managing risk." },
      { label: "Growth: \"I'm in this for strong long-term growth.\"", min: 3.41, max: 5, description: "You accept short-term volatility as the price of long-term gains. You're growth-focused, curious, and able to stay calm through market noise." }
    ];
    let totalScore = 0;
    let totalWeight = 0;
    Object.entries(answers).forEach(([questionId, answer]) => {
      const qid = parseInt(questionId);
      if (qid < 1 || qid > 9) return;
      const question = questions.find(q => q.id === qid);
      if (!question || !answer) return; // Edge case: skip unanswered
      const weight = weights[qid] || 1;
      let score = 1; // Default score
      const idx = question.options.findIndex(o => Array.isArray(answer) ? answer.includes(o) : o === answer);
      // Step 4: Edge case protection
      if (idx !== -1 && riskScoreMap[qid] && riskScoreMap[qid][idx]) {
        if (Array.isArray(answer)) {
          const optionScores = answer.map(opt => {
            const optIdx = question.options.findIndex(o => o === opt);
            return riskScoreMap[qid][optIdx] || 1;
          });
          score = optionScores.reduce((a, b) => a + b, 0) / optionScores.length;
        } else {
          score = riskScoreMap[qid][idx];
        }
      }
      totalScore += score * weight;
      totalWeight += weight;
    });
    const avgScore = totalWeight > 0 ? totalScore / totalWeight : 1;
    // Step 5: Find the matching profile
    const profile = riskProfiles.find(p => avgScore >= p.min && avgScore <= p.max) || riskProfiles[0];
    return {
      avgScore: avgScore.toFixed(2),
      riskProfile: profile.label,
      riskProfileDescription: profile.description
    };
  };

  useEffect(() => {
    if (user && user.preferences) {
      const userAnswers = user.preferences.answers || {};
      setAnswers(userAnswers);
      setIsEditing(true);
    }
  }, [user]);

  useEffect(() => {
    // Fetch assets for question 10 from database (crypto, stocks, forex, futures)
    const fetchAssets = async () => {
      try {
        const response = await apiService.getPreferenceList();
        
        // Flatten all assets from different categories with category labels
        const allAssets = [];
        const categoryLabels = {
          'cryptocurrencies': 'Crypto',
          'us_stocks': 'Stock',
          'forex_pairs': 'Forex',
          'metal_futures': 'Futures'
        };

        // Process each category
        Object.entries(response.assets).forEach(([categoryKey, assets]) => {
          const categoryLabel = categoryLabels[categoryKey];
          assets.forEach(asset => {
            // Format: "Bitcoin (BTC) - Crypto"
            allAssets.push({
              display: `${asset.name} (${asset.symbol}) - ${categoryLabel}`,
              name: asset.name,
              symbol: asset.symbol,
              category: categoryLabel
            });
          });
        });

        // Sort by category first, then by name
        allAssets.sort((a, b) => {
          if (a.category !== b.category) {
            return a.category.localeCompare(b.category);
          }
          return a.name.localeCompare(b.name);
        });

        const formatted = allAssets.map(asset => asset.display);

        // Normalize existing answers to new format
        setAnswers(prev => {
          const prevQ10 = prev[10];
          if (!prevQ10 || !Array.isArray(prevQ10)) return prev;

          // Create lookup maps for normalization
          const nameToDisplay = {};
          const symbolToDisplay = {};
          allAssets.forEach(asset => {
            nameToDisplay[asset.name.toLowerCase()] = asset.display;
            symbolToDisplay[asset.symbol.toLowerCase()] = asset.display;
          });

          const normalized = prevQ10.map(v => {
            if (typeof v !== 'string') return v;
            const raw = v.trim();
            
            // If already in new format, keep it
            if (formatted.includes(raw)) return raw;

            // Try to match by name or symbol
            const namePart = raw.split('(')[0].trim().toLowerCase();
            if (nameToDisplay[namePart]) return nameToDisplay[namePart];

            // Try to extract symbol from parentheses
            const match = raw.match(/\(([^)]+)\)/);
            if (match && symbolToDisplay[match[1].toLowerCase()]) {
              return symbolToDisplay[match[1].toLowerCase()];
            }

            // Return as-is if no match found
            return raw;
          });

          return { ...prev, 10: normalized };
        });

        setQuestions(prevQs => prevQs.map(q =>
          q.id === 10 ? { ...q, options: formatted } : q
        ));
      } catch (e) {
        console.error('Error fetching preference list:', e);
      }
    };
    fetchAssets();
  }, []);

  const handleSubmit = async () => {
    setIsSubmitting(true);

    let finalAnswers = { ...answers };

    // Always recalculate scores from current answers before saving
    const scores = calculateScores(finalAnswers || {});
    const preferences = {
      answers: finalAnswers || {},
      scores: scores || {},
      completed: true,
      completedAt: new Date().toISOString()
    };
    try {
      await updateUserPreferences(preferences);
      navigate('/dashboard');
    } catch (error) {
      console.error('Error saving preferences:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  const currentQuestion = questions[currentQuestionIndex];
  const isLastQuestion = currentQuestionIndex === questions.length - 1;
  const hasAnsweredCurrent = answers[currentQuestion.id];

  // Special validation for the asset preference question
  const isValidAssetSelection = () => {
    if (currentQuestion.id === 10) {
      const selection = answers[currentQuestion.id];
      if (!selection || !Array.isArray(selection)) return false;
      return selection.length >= 1 && selection.length <= 8;
    }
    return hasAnsweredCurrent;
  };

  const isQuestionDisabled = (questionId) => {
    return false;
  };

  if (!user) {
    return <div>Loading...</div>;
  }

  return (
    <div className="min-h-screen bg-background py-8 px-4 flex flex-col items-center justify-center mt-10">
      <div className="text-center mb-12 max-w-2xl">
        <h1 className="text-4xl md:text-5xl font-bold mb-4 bg-clip-text text-primary">
          Investment Profile Assessment
        </h1>
        <p className="text-muted-foreground text-base md:text-lg mb-8 leading-relaxed">
          {isEditing 
            ? "Review and update your investment preferences to get personalized recommendations"
            : "Help us understand your investment style to provide personalized recommendations"
          }
        </p>
        {isEditing && (
          <div className="bg-gradient-to-br from-primary/10 to-purple-600/10 border border-primary/30 rounded-xl p-4 mb-8">
            <span className="text-primary font-semibold text-sm block">
              📝 Editing Mode - Your previous answers are loaded below
            </span>
            {currentQuestion.id === 10 && Array.isArray(answers[10]) && (
              <div className="bg-gradient-to-br from-green-500/10 to-emerald-600/10 border border-green-500/30 rounded-lg p-3 mt-3">
                <span className="text-green-500 font-semibold text-sm">
                  Selected {answers[10].length}/{currentQuestion.maxSelections || 8} assets —— Click any selected asset to deselect it
                </span>
              </div>
            )}
          </div>
        )}
        <div className="w-full h-2 bg-muted/30 rounded-full overflow-hidden mb-4">
          <div 
            className="h-full bg-gradient-to-r from-blue-900 to-blue-600 rounded-full transition-all duration-300 ease-out" 
            style={{ width: `${((currentQuestionIndex + 1) / questions.length) * 100}%` }}
          ></div>
        </div>
        <span className="text-primary text-sm font-medium">
          Question {currentQuestionIndex + 1} of {questions.length}
        </span>
      </div>

      <div className="w-full max-w-3xl mb-12">
        <QuestionCard
          question={currentQuestion}
          onAnswer={handleAnswer}
          selectedAnswer={answers[currentQuestion.id]}
          disabled={isQuestionDisabled(currentQuestion.id)}
        />
      </div>

      <div className="flex flex-col sm:flex-row gap-4 justify-center items-center w-full max-w-md">
        <button
          className="w-full sm:w-auto min-w-[140px] px-6 py-3 bg-background/80 hover:bg-background text-muted-foreground hover:text-foreground border border-border rounded-xl font-semibold transition-all duration-300 disabled:opacity-50 disabled:cursor-not-allowed"
          onClick={handlePrevious}
          disabled={currentQuestionIndex === 0}
        >
          ← Previous
        </button>
        
        {isLastQuestion ? (
          <button
            className="w-full sm:w-auto min-w-[140px] px-6 py-3 bg-gradient-to-r from-green-500 to-emerald-600 hover:shadow-lg hover:shadow-green-500/30 text-white rounded-xl font-semibold transition-all duration-300 hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
            onClick={handleSubmit}
            disabled={!isValidAssetSelection() || isSubmitting}
          >
            {isSubmitting ? 'Saving...' : (isEditing ? 'Update Preferences' : 'Complete Assessment')}
          </button>
        ) : (
          <button
            className="w-full sm:w-auto min-w-[140px] px-6 py-3 bg-primary hover:shadow-lg hover:shadow-primary/30 text-primary-foreground rounded-xl font-semibold transition-all duration-300 hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none"
            onClick={handleNext}
            disabled={!isValidAssetSelection()}
          >
            Next →
          </button>
        )}
      </div>
    </div>
  );
};

export default Preferences;