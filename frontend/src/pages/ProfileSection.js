import React, { useState } from 'react';
import RangeSelector from '../components/Rangeseletor';
import { useAuth } from '../context/AuthContext';
import { useNavigate } from 'react-router-dom';

const ProfileSection = () => {
    const navigate = useNavigate();
    const [isSubmitting, setIsSubmitting] = useState(false);
    const questions = [
        "How likely are you to add to a position after a 5–10% drop?",
        "How often do you check your portfolio?",
        "How uncomfortable do you feel when others profit while you are not invested?",
        "How likely are you to deviate from your plan when people around you are buying?",
        "How prone are you to making rushed, unplanned trades?",
        "How uncomfortable do you feel during volatile market conditions?",
        "I have a clearly defined trading plan.",
        "How regularly do you use stop-loss orders?",
        "How frequently do you trade?",
        "During major market downturns, what have you typically done?",
    ];

    const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
    const [answers, setAnswers] = useState({});
    const { updateUserPreferences } = useAuth();

    const handleRangeChange = (value) => {
        setAnswers(prev => ({
            ...prev,
            [currentQuestionIndex]: Number(value)
        }));
    };

    const handleNext = () => {
        if (currentQuestionIndex < questions.length - 1) {
            setCurrentQuestionIndex(idx => idx + 1);
        }
    };

    const handlePrevious = () => {
        if (currentQuestionIndex > 0) {
            setCurrentQuestionIndex(idx => idx - 1);
        }
    };

    const hasAnsweredCurrent = answers[currentQuestionIndex] !== undefined;
    const isLastQuestion = currentQuestionIndex === questions.length - 1;

    const calculateRiskProfile = (answers) => {
        // Configuration for each question: weight and whether to invert the score
        // Invert: true means 100 is Low Risk, 0 is High Risk
        // Invert: false means 100 is High Risk, 0 is Low Risk
        const questionConfig = {
            0: { weight: 1, invert: false }, // Add after drop (High = Aggressive)
            1: { weight: 1, invert: false }, // Check portfolio (High = Active/Anxious)
            2: { weight: 1, invert: false }, // FOMO (High = Emotional/Risky)
            3: { weight: 1, invert: false }, // Herd (High = Emotional/Risky)
            4: { weight: 1, invert: false }, // Rushed trades (High = Impulsive/Risky)
            5: { weight: 1, invert: true },  // Volatility discomfort (High discomfort = Low risk tolerance)
            6: { weight: 1, invert: true },  // Defined plan (High = Disciplined/Managed Risk)
            7: { weight: 1, invert: true },  // Stop-loss (High = Managed Risk)
            8: { weight: 1, invert: false }, // Freq trade (High = Active/Risky)
            9: { weight: 1, invert: false }, // Downturn behavior (Assume 100=Buy/Hold, 0=Sell)
        };

        let totalScore = 0;
        let totalWeight = 0;

        Object.entries(answers).forEach(([index, value]) => {
            const config = questionConfig[index];
            if (!config) return;

            let score = Number(value);
            if (config.invert) {
                score = 100 - score;
            }

            totalScore += score * config.weight;
            totalWeight += config.weight;
        });

        const avgScore = totalWeight > 0 ? totalScore / totalWeight : 0;

        let category = "";
        if (avgScore < 33.33) {
            category = "low risk–inclined";
        } else if (avgScore < 66.66) {
            category = "moderate risk–inclined";
        } else {
            category = "high risk–inclined";
        }

        return { score: avgScore, category };
    };

    const handleFinish = async() => {
        let finalAnswers = { ...answers };
        setIsSubmitting(true);

        // Always recalculate scores from current answers before saving
        const scores = calculateRiskProfile(finalAnswers);
        const preferences = {
        answers: finalAnswers || {},
        scores: scores || {},
        completed: true,
        completedAt: new Date().toISOString()
        };
        navigate('/dashboard');
        console.log('Final Preferences to Save:', preferences);
        // try {
        //     await updateUserPreferences(preferences);
        //     navigate('/dashboard');
        //     } catch (error) {
        //     console.error('Error saving preferences:', error);
        //     } finally {
        //     setIsSubmitting(false);
        // }
    };

    return (
        <div className="min-h-screen bg-background py-8 px-4 mt-10 flex flex-col items-center">
            <h1 className="font-bold text-center mb-2">Investment Profile Assessment</h1>
            <span className='mb-8 text-center'>Review and update your investment preferences to get personalized recommendations</span>

            <div className="text-center mb-6 w-full max-w-2xl">
                <div className="w-full h-2 bg-muted/30 rounded-full overflow-hidden mb-2">
                    <div
                        className="h-full bg-gradient-to-r from-blue-900 to-blue-600 rounded-full transition-all duration-300 ease-out"
                        style={{ width: `${((currentQuestionIndex + 1) / questions.length) * 100}%` }}
                    ></div>
                </div>
                <span className="text-primary text-sm font-medium">
                    Question {currentQuestionIndex + 1} of {questions.length}
                </span>
            </div>

            <div className="w-full max-w-3xl mb-8">
                <RangeSelector
                    key={currentQuestionIndex}
                    question={questions[currentQuestionIndex]}
                    onChange={handleRangeChange}
                />
            </div>

            <div className="flex gap-4 justify-center items-center w-full max-w-md">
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
                        disabled={!hasAnsweredCurrent}
                        onClick={handleFinish}
                    >
                        Finish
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