import React, { useState, useEffect, useRef } from 'react';
import { 
  FileText, Sparkles, CheckCircle2, XCircle, AlertCircle, 
  RotateCcw, History, ArrowRight, BookOpen, Award, BarChart3, 
  Clock, Lightbulb, Copy, Check, ChevronDown, ChevronUp, Share2
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

const API_BASE = '/api/v1/mains';

const PRESET_QUESTIONS = [
  {
    id: '1',
    subject: 'Polity & Governance (GS-2)',
    marks: 10,
    words: 150,
    question: 'Discuss the significance of the Preamble to the Constitution of India. Can it be amended under Article 368?',
  },
  {
    id: '2',
    subject: 'Polity & Governance (GS-2)',
    marks: 15,
    words: 250,
    question: 'Evaluate the efficacy of Panchayati Raj Institutions (PRIs) in deepening grassroots democracy since the 73rd Constitutional Amendment.',
  },
  {
    id: '3',
    subject: 'Modern History (GS-1)',
    marks: 10,
    words: 150,
    question: 'How did the Non-Cooperation Movement of 1920-22 transform the nature of the Indian National Movement from an elite struggle to a mass movement?',
  },
  {
    id: '4',
    subject: 'Indian Economy (GS-3)',
    marks: 15,
    words: 250,
    question: 'Examine the bottlenecks impeding India’s manufacturing sector growth. How does the Production Linked Incentive (PLI) scheme address these challenges?',
  },
  {
    id: '5',
    subject: 'Ethics & Integrity (GS-4)',
    marks: 10,
    words: 150,
    question: 'Explain the difference between "law" and "ethics". How do public servants navigate conflicts between legal mandates and moral obligations?',
  }
];

const MainsEvaluator = () => {
  // ── States ────────────────────────────────────────────────────────────────
  const [question, setQuestion] = useState(PRESET_QUESTIONS[0].question);
  const [subject, setSubject] = useState(PRESET_QUESTIONS[0].subject);
  const [maxMarks, setMaxMarks] = useState(10);
  const [userAnswer, setUserAnswer] = useState('');
  const [isCustomQuestion, setIsCustomQuestion] = useState(false);

  // Evaluation States
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluation, setEvaluation] = useState(null);
  const [errorMsg, setErrorMsg] = useState(null);
  const [activeTab, setActiveTab] = useState('evaluation'); // 'evaluation' | 'model_answer' | 'history'
  const [copiedModelAnswer, setCopiedModelAnswer] = useState(false);

  // History State
  const [evalHistory, setEvalHistory] = useState(() => {
    try {
      const saved = localStorage.getItem('upsc_mains_eval_history');
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem('upsc_mains_eval_history', JSON.stringify(evalHistory));
    } catch (e) {
      console.error('Failed to save mains history:', e);
    }
  }, [evalHistory]);

  // Word Count Calculation
  const countWords = (text) => {
    const matches = text.trim().match(/\b\w+\b/g);
    return matches ? matches.length : 0;
  };

  const wordCount = countWords(userAnswer);
  const targetWords = maxMarks === 10 ? 150 : 250;

  const getWordCountColor = () => {
    if (wordCount === 0) return 'text-gray-400';
    if (wordCount < targetWords * 0.6) return 'text-amber-500';
    if (wordCount <= targetWords * 1.15) return 'text-green-600 font-bold';
    return 'text-red-500 font-bold';
  };

  // ── Handlers ──────────────────────────────────────────────────────────────
  const handleSelectPreset = (preset) => {
    setQuestion(preset.question);
    setSubject(preset.subject);
    setMaxMarks(preset.marks);
    setIsCustomQuestion(false);
  };

  const handleEvaluate = async () => {
    setErrorMsg(null);
    if (!question.trim()) {
      setErrorMsg('Please enter or select a question.');
      return;
    }
    if (wordCount < 20) {
      setErrorMsg('Answer is too short. Please write at least 20 words for a meaningful UPSC evaluation.');
      return;
    }

    setIsEvaluating(true);
    try {
      const res = await fetch(`${API_BASE}/evaluate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: question.trim(),
          user_answer: userAnswer.trim(),
          max_marks: maxMarks,
          subject: subject
        })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || 'Evaluation failed. Please try again.');
      }

      const data = await res.json();
      setEvaluation(data);
      setActiveTab('evaluation');

      // Add to history
      const historyItem = {
        id: Date.now(),
        date: new Date().toLocaleDateString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }),
        question,
        subject,
        maxMarks,
        wordCount,
        score: data.total_score,
        percentage: data.score_percentage,
        performanceBand: data.performance_band,
        evaluation: data
      };
      setEvalHistory(prev => [historyItem, ...prev.slice(0, 19)]);
    } catch (err) {
      console.error('Mains Evaluation error:', err);
      setErrorMsg(err.message || 'Failed to connect to evaluation engine.');
    } finally {
      setIsEvaluating(false);
    }
  };

  const handleCopyModelAnswer = () => {
    if (evaluation?.model_answer) {
      navigator.clipboard.writeText(evaluation.model_answer);
      setCopiedModelAnswer(true);
      setTimeout(() => setCopiedModelAnswer(false), 2000);
    }
  };

  const loadFromHistory = (item) => {
    setQuestion(item.question);
    setSubject(item.subject);
    setMaxMarks(item.maxMarks);
    setEvaluation(item.evaluation);
    setActiveTab('evaluation');
  };

  return (
    <div className="p-4 md:p-8 w-full flex-1 mx-auto pb-32 md:pb-24 flex flex-col">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-8">
        <div>
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center shadow-sm">
              <FileText size={20} />
            </div>
            <h2 className="text-2xl md:text-3xl font-black text-[#0f2242] tracking-tight">
              Mains Answer Evaluator
            </h2>
          </div>
          <p className="text-xs text-gray-500 mt-1.5">
            Get instant UPSC CSE examiner-level rubrics, score breakdown, and ideal model answers.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {evalHistory.length > 0 && (
            <button
              onClick={() => setActiveTab(activeTab === 'history' ? 'evaluation' : 'history')}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-2xl border font-bold text-xs transition-all ${
                activeTab === 'history'
                  ? 'bg-[#0f2242] text-white border-[#0f2242]'
                  : 'bg-white border-gray-200 hover:border-[#0f2242] text-[#0f2242]'
              }`}
            >
              <History size={15} className="text-amber-500" /> Past Evaluations ({evalHistory.length})
            </button>
          )}
        </div>
      </div>

      {/* Main Workspace Layout */}
      {activeTab === 'history' ? (
        /* History View */
        <div className="bg-white rounded-3xl border border-gray-100 p-6 md:p-8 shadow-xl space-y-4">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-black text-[#0f2242]">Evaluation History</h3>
            <button
              onClick={() => setActiveTab('evaluation')}
              className="text-xs font-bold text-gray-500 hover:text-[#0f2242]"
            >
              Back to Evaluator
            </button>
          </div>
          <div className="space-y-3">
            {evalHistory.map(item => (
              <div
                key={item.id}
                onClick={() => loadFromHistory(item)}
                className="p-4 border border-gray-100 hover:border-amber-400 rounded-2xl cursor-pointer hover:shadow-md transition-all flex items-center justify-between gap-4"
              >
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-[10px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full bg-amber-50 text-amber-700">
                      {item.subject}
                    </span>
                    <span className="text-[10px] text-gray-400">{item.date}</span>
                  </div>
                  <h4 className="text-xs font-bold text-gray-800 line-clamp-1">{item.question}</h4>
                </div>
                <div className="text-right shrink-0">
                  <span className="text-base font-black text-[#0f2242]">
                    {item.score} / {item.maxMarks}
                  </span>
                  <p className="text-[10px] font-bold text-green-600">{item.performanceBand}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        /* Writing & Evaluation Form */
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          
          {/* Left Column: Input Form (7 cols) */}
          <div className="lg:col-span-7 space-y-6">
            
            {/* Question Selector Card */}
            <div className="bg-white rounded-3xl border border-gray-100 p-6 md:p-8 shadow-xl space-y-5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-bold text-gray-400 uppercase tracking-widest">
                  1. UPSC Mains Question
                </label>
                <div className="flex gap-2">
                  <button
                    onClick={() => setIsCustomQuestion(false)}
                    className={`px-3 py-1 rounded-xl text-[11px] font-bold transition-all ${
                      !isCustomQuestion ? 'bg-[#0f2242] text-white' : 'bg-gray-100 text-gray-600'
                    }`}
                  >
                    PYQs
                  </button>
                  <button
                    onClick={() => setIsCustomQuestion(true)}
                    className={`px-3 py-1 rounded-xl text-[11px] font-bold transition-all ${
                      isCustomQuestion ? 'bg-[#0f2242] text-white' : 'bg-gray-100 text-gray-600'
                    }`}
                  >
                    Custom Question
                  </button>
                </div>
              </div>

              {!isCustomQuestion ? (
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-1.5 mb-2">
                    {PRESET_QUESTIONS.map(p => (
                      <button
                        key={p.id}
                        onClick={() => handleSelectPreset(p)}
                        className={`text-[11px] font-bold px-3 py-1.5 rounded-xl border transition-all text-left ${
                          question === p.question
                            ? 'bg-amber-50 border-amber-400 text-amber-900 shadow-sm'
                            : 'bg-gray-50 border-gray-100 text-gray-600 hover:bg-gray-100'
                        }`}
                      >
                        {p.subject.split('(')[0].trim()} ({p.marks}M)
                      </button>
                    ))}
                  </div>
                  <div className="p-4 bg-gray-50 border border-gray-200 rounded-2xl">
                    <p className="text-xs font-bold text-gray-500 uppercase tracking-wider mb-1">{subject} • {maxMarks} Marks</p>
                    <p className="text-sm font-bold text-[#0f2242] leading-relaxed">{question}</p>
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  <textarea
                    rows={3}
                    placeholder="Type or paste your UPSC Mains question here..."
                    value={question}
                    onChange={e => setQuestion(e.target.value)}
                    className="w-full p-4 bg-gray-50 border border-gray-200 rounded-2xl text-sm font-bold text-[#0f2242] outline-none focus:border-[#0f2242] focus:bg-white transition-all shadow-sm"
                  />
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-[10px] font-bold text-gray-400 uppercase tracking-wider block mb-1">Subject</label>
                      <input
                        type="text"
                        placeholder="e.g. GS-2 Polity, GS-3 Economy..."
                        value={subject}
                        onChange={e => setSubject(e.target.value)}
                        className="w-full p-2.5 bg-gray-50 border border-gray-200 rounded-xl text-xs font-bold text-[#0f2242] outline-none"
                      />
                    </div>
                    <div>
                      <label className="text-[10px] font-bold text-gray-400 uppercase tracking-wider block mb-1">Max Marks</label>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => setMaxMarks(10)}
                          className={`flex-1 py-2 rounded-xl text-xs font-bold border transition-all ${
                            maxMarks === 10 ? 'bg-[#0f2242] text-white border-[#0f2242]' : 'bg-gray-50 text-gray-600'
                          }`}
                        >
                          10 M (150w)
                        </button>
                        <button
                          type="button"
                          onClick={() => setMaxMarks(15)}
                          className={`flex-1 py-2 rounded-xl text-xs font-bold border transition-all ${
                            maxMarks === 15 ? 'bg-[#0f2242] text-white border-[#0f2242]' : 'bg-gray-50 text-gray-600'
                          }`}
                        >
                          15 M (250w)
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Answer Writing Area Card */}
            <div className="bg-white rounded-3xl border border-gray-100 p-6 md:p-8 shadow-xl space-y-4">
              <div className="flex items-center justify-between">
                <label className="text-xs font-bold text-gray-400 uppercase tracking-widest">
                  2. Your Written Answer
                </label>
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-gray-400 font-medium">Target: {targetWords} words</span>
                  <span className="text-gray-300">•</span>
                  <span className={getWordCountColor()}>
                    {wordCount} words
                  </span>
                </div>
              </div>

              <textarea
                rows={12}
                placeholder="Write your answer here (Introduction, Body points with subheadings, Conclusion)...\n\nTip: Follow standard UPSC format with clear sub-headings and bullet points."
                value={userAnswer}
                onChange={e => setUserAnswer(e.target.value)}
                className="w-full p-5 bg-gray-50/70 border border-gray-200 rounded-2xl text-sm leading-relaxed text-gray-800 placeholder:text-gray-300 outline-none focus:border-[#0f2242] focus:bg-white transition-all shadow-inner font-normal resize-y"
              />

              {errorMsg && (
                <div className="p-3.5 bg-red-50 border border-red-200 rounded-xl flex items-center gap-2 text-red-600 text-xs font-bold">
                  <AlertCircle size={16} className="shrink-0" />
                  <span>{errorMsg}</span>
                </div>
              )}

              <button
                onClick={handleEvaluate}
                disabled={isEvaluating}
                className="w-full bg-gradient-to-r from-[#0f2242] to-[#1e3f7a] hover:from-[#132c54] hover:to-[#254b8c] text-white font-black py-4 rounded-2xl transition-all shadow-xl shadow-[#0f2242]/20 hover:shadow-2xl active:scale-[0.99] flex items-center justify-center gap-3 text-sm disabled:opacity-50"
              >
                {isEvaluating ? (
                  <>
                    <div className="w-5 h-5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                    <span>UPSC Examiner is Reviewing Your Answer...</span>
                  </>
                ) : (
                  <>
                    <Sparkles size={18} className="text-amber-400" />
                    <span>Evaluate Mains Answer ({maxMarks} Marks)</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Right Column: Evaluation & Feedback Results (5 cols) */}
          <div className="lg:col-span-5 space-y-6">
            {!evaluation ? (
              <div className="bg-white rounded-3xl border border-gray-100 p-8 shadow-xl text-center space-y-4 h-full flex flex-col items-center justify-center min-h-[420px]">
                <div className="w-16 h-16 rounded-3xl bg-amber-50 text-amber-600 flex items-center justify-center mx-auto shadow-sm">
                  <Award size={32} />
                </div>
                <div>
                  <h3 className="text-lg font-black text-[#0f2242]">Ready for Evaluation</h3>
                  <p className="text-xs text-gray-400 max-w-xs mx-auto mt-1 leading-relaxed">
                    Write your Mains answer on the left and submit. You will receive rubric scores, identified content gaps, missing landmark cases, and an ideal model answer.
                  </p>
                </div>
                <div className="bg-gray-50 rounded-2xl p-4 w-full text-left space-y-2 text-xs font-semibold text-gray-600">
                  <div className="flex items-center gap-2 text-[#0f2242] font-bold text-[11px] uppercase tracking-wider">
                    <Sparkles size={14} className="text-amber-500" /> Evaluator Features:
                  </div>
                  <p className="flex items-center gap-1.5"><CheckCircle2 size={13} className="text-green-500" /> 4-Part Rubric Scoring (Intro, Body, Structure, Conclusion)</p>
                  <p className="flex items-center gap-1.5"><CheckCircle2 size={13} className="text-green-500" /> Missing Articles, Committee &amp; Case Law value-adds</p>
                  <p className="flex items-center gap-1.5"><CheckCircle2 size={13} className="text-green-500" /> Side-by-side ideal Model UPSC Answer</p>
                </div>
              </div>
            ) : (
              <div className="space-y-6">
                
                {/* Score Banner */}
                <div className="bg-gradient-to-br from-[#0f2242] to-[#1e3f7a] rounded-3xl p-6 text-white shadow-xl">
                  <div className="flex justify-between items-start mb-4">
                    <div>
                      <span className="text-[10px] font-bold uppercase tracking-widest text-amber-400">
                        Evaluated Score
                      </span>
                      <h3 className="text-3xl font-black mt-1">
                        {evaluation.total_score} <span className="text-lg font-semibold text-white/70">/ {evaluation.max_score}</span>
                      </h3>
                    </div>
                    <span className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
                      evaluation.score_percentage >= 60
                        ? 'bg-green-500/20 text-green-300 border border-green-500/30'
                        : evaluation.score_percentage >= 45
                        ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                        : 'bg-red-500/20 text-red-300 border border-red-500/30'
                    }`}>
                      {evaluation.performance_band} ({evaluation.score_percentage}%)
                    </span>
                  </div>

                  <p className="text-xs text-white/80 leading-relaxed italic border-t border-white/10 pt-3">
                    "{evaluation.overall_verdict}"
                  </p>
                </div>

                {/* Rubrics Breakdown Card */}
                <div className="bg-white rounded-3xl border border-gray-100 p-6 shadow-xl space-y-4">
                  <h4 className="text-xs font-bold text-gray-400 uppercase tracking-widest flex items-center gap-2">
                    <BarChart3 size={15} className="text-amber-500" /> 4-Point UPSC Rubric Breakdown
                  </h4>

                  <div className="space-y-3">
                    {evaluation.rubric_breakdown.map((r, i) => {
                      const pct = Math.round((r.score / r.max_score) * 100);
                      return (
                        <div key={i} className="p-3 bg-gray-50 rounded-2xl space-y-1.5 border border-gray-100">
                          <div className="flex justify-between text-xs font-bold">
                            <span className="text-[#0f2242]">{r.criterion}</span>
                            <span className="text-gray-700">{r.score} / {r.max_score}</span>
                          </div>
                          <div className="h-2 w-full bg-gray-200 rounded-full overflow-hidden">
                            <div
                              className={`h-full rounded-full transition-all duration-500 ${
                                pct >= 70 ? 'bg-green-500' : pct >= 45 ? 'bg-amber-500' : 'bg-red-500'
                              }`}
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                          <p className="text-[11px] text-gray-500 leading-snug">{r.feedback}</p>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Missing Value-Adds / Gold Nugget Recommendations */}
                {evaluation.missing_value_adds?.length > 0 && (
                  <div className="bg-amber-50/60 border border-amber-200 rounded-3xl p-6 shadow-md space-y-3">
                    <h4 className="text-xs font-bold text-amber-900 uppercase tracking-widest flex items-center gap-2">
                      <Lightbulb size={16} className="text-amber-600" /> High-Scoring Value Additions (Missing)
                    </h4>
                    <p className="text-[11px] text-amber-800">
                      Citing these specific provisions, reports, and judgments would elevate this to top marks:
                    </p>
                    <ul className="space-y-1.5">
                      {evaluation.missing_value_adds.map((m, idx) => (
                        <li key={idx} className="text-xs text-amber-950 font-semibold flex items-start gap-2">
                          <span className="w-1.5 h-1.5 rounded-full bg-amber-500 mt-1.5 shrink-0" />
                          <span>{m}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Model UPSC Answer Tab / Accordion */}
                <div className="bg-white rounded-3xl border border-gray-100 p-6 shadow-xl space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="text-xs font-bold text-[#0f2242] uppercase tracking-widest flex items-center gap-2">
                      <BookOpen size={16} className="text-blue-600" /> Model UPSC CSE Answer
                    </h4>
                    <button
                      onClick={handleCopyModelAnswer}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-xl bg-gray-100 hover:bg-gray-200 text-gray-700 text-[10px] font-bold transition-colors"
                    >
                      {copiedModelAnswer ? <Check size={12} className="text-green-600" /> : <Copy size={12} />}
                      {copiedModelAnswer ? 'Copied' : 'Copy'}
                    </button>
                  </div>
                  <div className="p-4 bg-gray-50 rounded-2xl text-xs text-gray-700 leading-relaxed max-h-80 overflow-y-auto whitespace-pre-wrap font-sans border border-gray-100">
                    {evaluation.model_answer}
                  </div>
                </div>

              </div>
            )}
          </div>

        </div>
      )}
    </div>
  );
};

export default MainsEvaluator;

