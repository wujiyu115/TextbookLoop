import { readFile, stat } from "node:fs/promises";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { InMemoryCredentialStore } from "@earendil-works/pi-ai";
import {
    createAgentSession, createExtensionRuntime, loadSkillsFromDir,
    ModelRuntime, SessionManager, SettingsManager,
} from "@earendil-works/pi-coding-agent";

async function generate({ config, system, user, skill_directory }) {
    const cwd = fileURLToPath(new URL(".", import.meta.url));
    const skillDir = skill_directory || fileURLToPath(new URL("./skills/teaching-animation/", import.meta.url));
    const skillFile = join(skillDir, "SKILL.md");
    const skillStats = await stat(skillFile);
    if (!skillStats.isFile() || skillStats.size > 64 * 1024) throw new Error("invalid skill file");
    const skills = loadSkillsFromDir({ dir: skillDir, source: "textbookloop" });
    const [skill] = skills.skills;
    if (skills.skills.length !== 1 || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(skill?.name)) {
        throw new Error("skill not available");
    }
    const exampleFile = join(skillDir, "references", "examples.json");
    const exampleStats = await stat(exampleFile).catch((error) => {
        if (error.code !== "ENOENT") throw error;
    });
    const references = exampleStats?.isFile() && exampleStats.size <= 128 * 1024 ? await readFile(exampleFile, "utf8") : "";
    const modelRuntime = await ModelRuntime.create({
        credentials: new InMemoryCredentialStore(), modelsPath: null, refreshOnCreate: false,
    });
    const gemini = config.provider === "gemini";
    const provider = "textbookloop";
    modelRuntime.registerProvider(provider, {
        api: gemini ? "google-generative-ai" : "openai-completions",
        baseUrl: config.base_url.replace(/\/+$/, ""),
        models: [{
            id: config.model, name: config.model, input: ["text"], reasoning: false,
            contextWindow: 128000, maxTokens: 8192,
            cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
            ...(gemini ? {} : { compat: { supportsStore: false, supportsUsageInStreaming: false } }),
        }],
    });
    await modelRuntime.setRuntimeApiKey(provider, config.api_key);
    const model = modelRuntime.getModel(provider, config.model);
    if (!model) throw new Error("model not available");
    const { session } = await createAgentSession({
        cwd, model, modelRuntime, thinkingLevel: "off", noTools: "all",
        settingsManager: SettingsManager.inMemory({ compaction: { enabled: false }, retry: { enabled: false } }),
        sessionManager: SessionManager.inMemory(cwd),
        // Do not discover user or workspace tools, packages, or instructions.
        resourceLoader: {
            getExtensions: () => ({ extensions: [], errors: [], runtime: createExtensionRuntime() }),
            getSkills: () => skills,
            getPrompts: () => ({ prompts: [], diagnostics: [] }),
            getThemes: () => ({ themes: [], diagnostics: [] }),
            getAgentsFiles: () => ({ agentsFiles: [] }),
            getSystemPrompt: () => references ? `${system}\n图解参考（只借鉴构图和步骤，不照搬主题）：\n${references}` : system,
            getSystemPromptSource: () => undefined,
            getAppendSystemPrompt: () => [],
            getAppendSystemPromptSources: () => [],
            extendResources: () => {},
            reload: async () => {},
        },
    });
    try {
        await session.prompt(`/skill:${skill.name} 学习资料与请求：\n${user}`);
        const last = session.messages.at(-1);
        const text = session.getLastAssistantText();
        if (!text || last?.role !== "assistant" || last.stopReason !== "stop") {
            throw new Error("no complete answer");
        }
        return text;
    } finally {
        session.dispose();
    }
}

try {
    let input = "";
    process.stdin.setEncoding("utf8");
    for await (const chunk of process.stdin) input += chunk;
    process.stdout.write(await generate(JSON.parse(input)));
} catch {
    // SDK/provider errors may contain request URLs, credentials, or prompts.
    process.stderr.write("Pi lesson generation failed\n");
    process.exitCode = 1;
}
