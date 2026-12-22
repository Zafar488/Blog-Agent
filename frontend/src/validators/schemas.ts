import { z } from "zod";

export const GenerateRequestSchema = z.object({
  topic: z.string().min(3, "Topic must be at least 3 characters").max(500),
  primary_keyword: z.string().max(150).optional().default(""),
  secondary_keywords: z.array(z.string()).default([]),
  audience: z.string().min(2).max(200),
  tone: z.string().min(2).max(64),
  language: z.string().min(2).max(64),
  category: z.string().min(2).max(64),
  word_count: z.number().int().min(300).max(5000),
  research_depth: z.enum(["light", "standard", "deep"]),
  mode: z.enum(["quick", "standard", "advanced"]),
  enable_images: z.boolean(),
  enable_seo: z.boolean(),
  enable_fact_check: z.boolean(),
});

export type GenerateRequestInput = z.infer<typeof GenerateRequestSchema>;
