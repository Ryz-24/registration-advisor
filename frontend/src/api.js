// THE ONLY FILE THAT TALKS TO THE BACKEND.
// Everything below returns sample data. Replace each body with a real call, e.g.
//   export const getCourses = () => fetch('/api/courses').then((r) => r.json());
// Keep the same shape and no page has to change. Text is always { en: "...", ar: "..." }.
import * as sample from './sampleData.js';

export const getPlan = async () => sample.plan;
export const getCourses = async () => sample.courseGroups;
export const readRequest = async (_text) => sample.constraints;
export const buildSchedules = async (_constraints) => sample.schedules;
export const askGuide = async (question) =>
  sample.answers.find((a) => a.question === question) ?? {
    question,
    answer: { en: 'Sample version: only the example questions have answers.', ar: 'نسخة تجريبية: الأسئلة الجاهزة فقط لها إجابات.' },
  };
export const uploadPlan = async (_file) => sample.plan;
export const deletePlan = async () => ({ ok: true });
export const confirmPlan = async (_answers) => ({ ok: true });
export const confirmSchedule = async (_option) => ({ ok: true });
export const askAdvisor = async (_option) => ({ ok: true });
