import { StarterQuestion } from "@/types";

export const STARTER_QUESTIONS: readonly StarterQuestion[] = [
  { id: 1, category: "💘 Crush & Confessions", question: "Who was your first MEC crush?" },
  { id: 2, category: "💘 Crush & Confessions", question: "Have you ever stalked an MECian?" },
  { id: 3, category: "💘 Crush & Confessions", question: "Ever liked your friend's crush?" },
  { id: 4, category: "💘 Crush & Confessions", question: "Secretly dating someone?" },
  { id: 5, category: "💘 Crush & Confessions", question: "Ever been rejected at MEC?" },
  { id: 6, category: "💘 Crush & Confessions", question: "Anyone you wish would text you?" },
  { id: 7, category: "💘 Crush & Confessions", question: "Have you ever faked a relationship?" },
  { id: 8, category: "💘 Crush & Confessions", question: "Ever had a crush on a senior?" },
  { id: 9, category: "💘 Crush & Confessions", question: "Junior or senior? 👀" },
  { id: 10, category: "💘 Crush & Confessions", question: "Who do you miss seeing on campus?" },
  { id: 11, category: "💘 Crush & Confessions", question: "Ever fallen for someone already taken?" },
  { id: 12, category: "💘 Crush & Confessions", question: "Have you ever sent a risky text and regretted it?" },
  { id: 13, category: "💀 Brutally honest", question: "What's your biggest red flag?" },
  { id: 14, category: "💀 Brutally honest", question: "Ever talked behind a friend's back?" },
  { id: 15, category: "💀 Brutally honest", question: "Have you ever ghosted someone?" },
  { id: 16, category: "💀 Brutally honest", question: "Ever pretended to be busy to avoid someone?" },
  { id: 17, category: "💀 Brutally honest", question: "Who's more dramatic, boys or girls?" },
  { id: 18, category: "💀 Brutally honest", question: "What's the biggest lie students tell?" },
  { id: 19, category: "💀 Brutally honest", question: "Ever cheated in an exam?" },
  { id: 20, category: "💀 Brutally honest", question: "Have you ever judged someone by their looks?" },
  { id: 21, category: "💀 Brutally honest", question: "What's your most toxic trait?" },
  { id: 22, category: "💀 Brutally honest", question: "Ever had a fake friendship?" },
  { id: 23, category: "🔥 MEC-specific spicy questions", question: "Which campus spot is best for secret dates?" },
  { id: 24, category: "🔥 MEC-specific spicy questions", question: "Ever skipped class to meet someone?" },
  { id: 25, category: "🔥 MEC-specific spicy questions", question: "Is MEC full of secret couples?" },
  { id: 26, category: "🔥 MEC-specific spicy questions", question: "Which semester has the most drama?" },
  { id: 27, category: "🔥 MEC-specific spicy questions", question: "Ever had a crush on a teacher?" },
  { id: 28, category: "🔥 MEC-specific spicy questions", question: "What's the biggest unspoken campus gossip?" },
  { id: 29, category: "🔥 MEC-specific spicy questions", question: "Have you ever been caught staring at someone?" },
  { id: 30, category: "🔥 MEC-specific spicy questions", question: "If your crush is reading this, what would you say?" },
];

export function getRandomStarterQuestion(excludeId?: number): StarterQuestion {
  const pool =
    excludeId !== undefined
      ? STARTER_QUESTIONS.filter((item) => item.id !== excludeId)
      : STARTER_QUESTIONS;
  const source = pool.length > 0 ? pool : STARTER_QUESTIONS;
  const idx = Math.floor(Math.random() * source.length);
  return source[idx];
}
