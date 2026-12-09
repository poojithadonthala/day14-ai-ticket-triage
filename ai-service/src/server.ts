import "dotenv/config";
import express from "express";
import cors from "cors";
import { appendFile, mkdir } from "node:fs/promises";
import { join } from "node:path";
import { groq } from "@ai-sdk/groq";
import { convertToModelMessages, generateText, streamText } from "ai";
import type { UIMessage } from "ai";
import { z } from "zod";

const app = express();
const PORT = Number(process.env.PORT || 3001);

const categories = [
  "Account Access",
  "Hardware",
  "Software",
  "Network",
  "Email",
  "Other",
] as const;

const priorities = ["Low", "Medium", "High"] as const;

app.use(cors({
  origin: process.env.FRONTEND_URL || "http://localhost:5173",
}));
app.use(express.json({ limit: "1mb" }));

app.get("/health", (_req, res) => {
  res.json({ status: "healthy", service: "ticket-ai-service" });
});

// Existing streaming chat endpoint
app.post("/api/chat", async (req, res) => {
  try {
    if (!process.env.GROQ_API_KEY) {
      return res.status(500).json({ error: "AI provider is not configured." });
    }

    const messages = req.body.messages as UIMessage[];

    if (!Array.isArray(messages) || messages.length === 0) {
      return res.status(400).json({ error: "A message is required." });
    }

    const result = streamText({
      model: groq("openai/gpt-oss-120b"),
      system:
        "You are an assistant for an employee support ticket application. " +
        "Help users describe issues clearly. Do not claim to create or update tickets.",
      messages: await convertToModelMessages(messages),
    });

    const response = result.toUIMessageStreamResponse({ sendReasoning: false });

    res.status(response.status);
    response.headers.forEach((value, key) => res.setHeader(key, value));

    if (!response.body) return res.end();

    const reader = response.body.getReader();

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        res.write(value);
      }
    } finally {
      reader.releaseLock();
      res.end();
    }
  } catch (error) {
    console.error("Chat endpoint error:", error);
    if (!res.headersSent) {
      res.status(500).json({ error: "Unable to process the chat request." });
    } else {
      res.end();
    }
  }
});

// AI ticket category and priority suggestion
app.post("/api/suggest", async (req, res) => {
  try {
    if (!process.env.GROQ_API_KEY) {
      return res.status(500).json({ error: "AI provider is not configured." });
    }

    const input = z.object({
      title: z.string().min(1).max(160),
      description: z.string().max(5000).default(""),
    }).safeParse(req.body);

    if (!input.success) {
      return res.status(400).json({ error: "Enter a valid ticket title and description." });
    }

    const result = await generateText({
      model: groq("openai/gpt-oss-120b"),
      system:
        "Classify employee support tickets. Return ONLY valid JSON with keys " +
        '"category" and "priority". Category must be one of: ' +
        categories.join(", ") +
        ". Priority must be Low, Medium, or High. " +
        "Use High for urgent business-impacting or access-blocking issues, " +
        "Medium for normal issues, and Low for minor requests.",
      prompt: `Ticket title: ${input.data.title}\nDescription: ${input.data.description}`,
    });

    const cleaned = result.text.replace(/```json|```/g, "").trim();
    const parsed = JSON.parse(cleaned);

    const suggestion = z.object({
      category: z.enum(categories),
      priority: z.enum(priorities),
    }).parse(parsed);

    res.json(suggestion);
  } catch (error) {
    console.error("Suggestion endpoint error:", error);
    res.status(500).json({ error: "Unable to generate a ticket suggestion." });
  }
});

// Log whether the user accepted or overrode the AI suggestion
app.post("/api/suggestions/log", async (req, res) => {
  try {
    const input = z.object({
      suggestedCategory: z.enum(categories),
      suggestedPriority: z.enum(priorities),
      selectedCategory: z.enum(categories),
      selectedPriority: z.enum(priorities),
    }).safeParse(req.body);

    if (!input.success) {
      return res.status(400).json({ error: "Invalid suggestion log data." });
    }

    const { suggestedCategory, suggestedPriority, selectedCategory, selectedPriority } =
      input.data;

    const decision =
      suggestedCategory === selectedCategory &&
      suggestedPriority === selectedPriority
        ? "accepted"
        : "overridden";

    const logEntry = {
      timestamp: new Date().toISOString(),
      ...input.data,
      decision,
    };

    const logDirectory = join(process.cwd(), "logs");
    await mkdir(logDirectory, { recursive: true });
    await appendFile(
      join(logDirectory, "suggestions.jsonl"),
      JSON.stringify(logEntry) + "\n",
      "utf8",
    );

    res.json({ logged: true, decision });
  } catch (error) {
    console.error("Suggestion logging error:", error);
    res.status(500).json({ error: "Unable to log the suggestion." });
  }
});

app.listen(PORT, () => {
  console.log(`Ticket AI service running at http://localhost:${PORT}`);
});
