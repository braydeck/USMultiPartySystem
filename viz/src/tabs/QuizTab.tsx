import { useEffect, useState } from 'react';
import { useDcStatehood } from '../lib/dc';
import { dcHouse, houseSeatsWithoutDC } from '../lib/dcHouse';
import type { QuizQuestion as QuizQuestionType, ClusterProfile, HouseSeat } from '../types';
import { QuizQuestion } from '../components/quiz/QuizQuestion';
import { QuizProgress } from '../components/quiz/QuizProgress';
import { QuizResult, type RankEntry } from '../components/quiz/QuizResult';
import { classifyQuiz, estimateFactorZScores, questionsFor, QUIZ_VERSION_SIZE, QUIZ_PLACEMENT, type QuizVersion } from '../utils/quizScoring';
import { useUrlState } from '../hooks/useUrlState';
import { F5_ORDER_WFP } from '../constants/parties';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { submitQuizResult, submitVibe, answersToVariableMap, track } from '../utils/analytics';
import { PAGE_TITLE, CARD_HINT } from '../constants/typography';

// LIB and DAL have no successor in the nine-party typology, so their old share links open the quiz.
// POP was renamed LP (Libertarian), so its old share links land on LP.
const RESULT_ALIASES = { POP: 'LP' };

interface Props {
  questions: QuizQuestionType[];
  clusters: ClusterProfile[];
  houseSeats: HouseSeat[];
}

export function QuizTab({ questions: allQuestions, clusters, houseSeats }: Props) {
  const [version, setVersion] = useState<QuizVersion | null>(null);
  const questions = version ? questionsFor(allQuestions, version) : [];
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [current, setCurrent] = useState(0);
  const [ranking, setRanking] = useState<RankEntry[] | null>(null);
  // Result party lives in the URL so it can be deep-linked / shared (?result=STY).
  const [resultParty, setResultParty] = useUrlState<string>('result', '', {
    allowed: [...F5_ORDER_WFP],
    push: true,
    aliases: RESULT_ALIASES,
  });
  const [submissionId, setSubmissionId] = useState<string>('');
  const [respondentFactors, setRespondentFactors] = useState<Record<string, number> | null>(null);

  // The House at the default settings, without DC unless DC statehood is on.
  const [dc] = useDcStatehood();
  const chamber = dc ? houseSeats : houseSeatsWithoutDC(houseSeats, dcHouse('stv', 'top7', 'double', '5')?.seats);
  const seatsById: Record<string, number> = Object.fromEntries(
    chamber.map(h => [String(h.party), h.national])
  );
  const chamberTotal = chamber.reduce((a, h) => a + h.national, 0);

  // The result is shorter than the last question's scroll position; start it at the heading, not under the sticky bar.
  useEffect(() => { if (resultParty) window.scrollTo(0, 0); }, [resultParty]);

  function handleSelect(value: number) {
    if (Object.keys(answers).length === 0) track('quiz_started');
    setAnswers(prev => ({ ...prev, [current]: value }));
  }

  function handleNext() {
    if (current < questions.length - 1) {
      setCurrent(c => c + 1);
    } else {
      const scores = classifyQuiz(questions, answers, version ?? 'short');
      const top: RankEntry[] = scores.slice(0, 4).map(s => {
        const cl = clusters.find(c => c.id === s.clusterId);
        return { party: cl?.party ?? '', partyName: cl?.partyName ?? '', prob: s.prob };
      });
      setRanking(top);
      setRespondentFactors(estimateFactorZScores(questions, answers, version ?? 'short'));
      if (top[0].party) {
        setResultParty(top[0].party);
        const id = crypto.randomUUID();
        setSubmissionId(id);
        submitQuizResult({
          id,
          result_party: top[0].party,
          answers: answersToVariableMap(questions, answers),
          variant: version ?? 'short',
          scores: top.map(t => ({ party: t.party, prob: t.prob })),
        });
      }
    }
  }

  function handleBack() {
    if (current > 0) setCurrent(c => c - 1);
  }

  function handleRetake() {
    setVersion(null);
    setAnswers({});
    setCurrent(0);
    setRanking(null);
    setResultParty('');
    setSubmissionId('');
    setRespondentFactors(null);
  }

  const consentNote = (
    <p className={`${CARD_HINT} text-center pt-2`}>
      Your answers are anonymous. I store the response and result to study which parties resonate, with no names, accounts, or IP addresses attached.
    </p>
  );

  // Result view — either just taken (ranking set) or arrived via a shared ?result=CODE link.
  if (resultParty) {
    const cluster = clusters.find(c => c.party === resultParty);
    if (cluster) {
      const isShared = !ranking;
      return (
        <div className="space-y-8">
          <div>
            <h2 className={`${PAGE_TITLE} mb-1`}>
              {isShared ? 'A Political Profile' : 'Your Political Profile'}
            </h2>
            <p className="text-muted-foreground text-sm">
              {isShared
                ? "Someone shared this result. Here's the party. Take the quiz yourself to find yours."
                : "Based on your answers, here's the party you align with most."}
            </p>
          </div>
          <QuizResult
            cluster={cluster}
            seats={seatsById[cluster.id] ?? 0}
            totalSeats={chamberTotal}
            shared={isShared}
            ranking={ranking ?? undefined}
            onRetake={handleRetake}
            submissionId={isShared ? undefined : submissionId}
            onVibe={isShared ? undefined : (v => { if (submissionId) submitVibe(submissionId, v, cluster.party); })}
            factors={isShared ? undefined : (respondentFactors ?? undefined)}
          />
          {consentNote}
        </div>
      );
    }
  }

  if (!version) {
    const choices: { v: QuizVersion; title: string }[] = [
      { v: 'short', title: 'Short quiz' },
      { v: 'long', title: 'Full quiz' },
    ];
    return (
      <div className="space-y-8 max-w-xl mx-auto">
        <div>
          <h2 className={`${PAGE_TITLE} mb-1`}>Which Party Are You?</h2>
          <p className="text-muted-foreground text-sm">
            Answer real survey questions and land in one of the 9 parties. The full quiz matches more survey respondents to their own party.
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          {choices.map(({ v, title }) => (
            <Card key={v} className="p-6 flex flex-col gap-3">
              <div className="text-lg font-semibold">{title}</div>
              <div className="text-sm text-muted-foreground">
                {QUIZ_VERSION_SIZE[v]} questions. Places {Math.round(QUIZ_PLACEMENT[v] * 100)}% of survey respondents in their own party.
              </div>
              <Button onClick={() => { setVersion(v); track('quiz_version', { version: v }); }} className="mt-auto">
                Start {QUIZ_VERSION_SIZE[v]} questions
              </Button>
            </Card>
          ))}
        </div>
        {consentNote}
      </div>
    );
  }

  const q = questions[current];
  const hasAnswer = answers[current] !== undefined;

  return (
    <div className="space-y-8 max-w-xl mx-auto">
      <div>
        <h2 className={`${PAGE_TITLE} mb-1`}>Which Party Are You?</h2>
        <p className="text-muted-foreground text-sm">
          {questions.length} questions to find which of the 9 parties best matches your political values.
        </p>
      </div>

      <QuizProgress current={current + 1} total={questions.length} />

      <Card className="p-6">
        <QuizQuestion
          question={q.question}
          hint={q.hint}
          domain={q.domain}
          section={q.section}
          instruction={q.instruction}
          selected={answers[current] ?? null}
          onSelect={handleSelect}
          options={q.options}
        />
      </Card>

      <div className="flex justify-between">
        <Button onClick={handleBack} disabled={current === 0} variant="secondary">
          Back
        </Button>
        <Button onClick={handleNext} disabled={!hasAnswer} variant="default">
          {current === questions.length - 1 ? 'See Results' : 'Next'}
        </Button>
      </div>
      {consentNote}
    </div>
  );
}
