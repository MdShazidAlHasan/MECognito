import { StarterQuestion } from "@/types";

export const STARTER_QUESTIONS: readonly StarterQuestion[] = [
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
  { id: 2, category: "💘 Crush & campus gossip", question: "Have you ever stalked an MECian?" },
  { id: 4, category: "💘 Crush & campus gossip", question: "Secretly dating someone?" },
  { id: 5, category: "💘 Crush & campus gossip", question: "Ever been rejected at MEC?" },
  { id: 6, category: "💘 Crush & campus gossip", question: "Anyone you wish would text you?" },
  { id: 7, category: "💘 Crush & campus gossip", question: "Have you ever faked a relationship?" },
  { id: 12, category: "💘 Crush & campus gossip", question: "Have you ever sent a risky text and regretted it?" },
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
