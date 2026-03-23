package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"strings"

	"github.com/joho/godotenv"
	"github.com/mark3labs/mcp-go/mcp"
	"github.com/mark3labs/mcp-go/server"
)

const RAG_URL = "http://localhost:8000"

func main() {
	godotenv.Load()
	s := server.NewMCPServer(
		"GitMind",
		"1.0.0",
		server.WithToolCapabilities(true),
	)

	s.AddTool(searchTool(), handleSearch)
	s.AddTool(askTool(), handleAsk)
	s.AddTool(ingestTool(), handleIngest)

	if err := server.ServeStdio(s); err != nil {
		log.Fatal(err)
	}
}

func ingestTool() mcp.Tool {
	return mcp.NewTool(
		"ingest_repo",
		mcp.WithDescription("Ingest a Github Repository into the knowledge base before so it can be searched. Call this before searching a Repo for the first time"),
		mcp.WithString("owner", mcp.Required(), mcp.Description("Github owner or org, e.g. 'torvalds'")),
		mcp.WithString("repo", mcp.Required(), mcp.Description("Repository name, e.g. 'Linux'")),
	)
}

func searchTool() mcp.Tool {
	return mcp.NewTool(
		"search_codebase",
		mcp.WithDescription("Search the codebase using hybrid semantic + keyword search. Use for finding code, functions, files, PRs, or issues."),
		mcp.WithString("query",
			mcp.Required(),
			mcp.Description("What to search for"),
		),
		mcp.WithString("filter_type",
			mcp.Description("Optional: source_file | pull_request | issue | commit"),
		),
	)
}

func askTool() mcp.Tool {
	return mcp.NewTool(
		"ask_codebase",
		mcp.WithDescription("Ask a question about the codebase and get a direct answer with sources."),
		mcp.WithString("question",
			mcp.Required(),
			mcp.Description("The question to answer"),
		),
	)
}

func handleIngest(ctx context.Context, req mcp.CallToolRequest) (*mcp.CallToolResult, error) {
	log.Println("RAG_URL inside handler:", RAG_URL)
	args := req.Params.Arguments.(map[string]any)
	owner, ok := args["owner"].(string)
	if !ok || owner == "" {
		return mcp.NewToolResultError("owner is missing!"), nil
	}
	repo, ok := args["repo"].(string)
	if !ok || repo == "" {
		return mcp.NewToolResultError("missing repo"), nil
	}

	body, _ := json.Marshal(map[string]any{
		"owner": owner,
		"repo":  repo,
		"clear": true,
	})
	resp, err := http.Post(RAG_URL+"/ingest", "application/json", bytes.NewBuffer(body))
	if err != nil {
		return mcp.NewToolResultError(err.Error()), nil
	}
	defer resp.Body.Close()
	var result map[string]any
	json.NewDecoder(resp.Body).Decode(&result)

	return mcp.NewToolResultText(
		fmt.Sprintf("Ingestion started for %s/%s", owner, repo),
	), nil
}
func handleSearch(ctx context.Context, req mcp.CallToolRequest) (*mcp.CallToolResult, error) {
	args := req.Params.Arguments.(map[string]any)

	query, ok := args["query"].(string)
	if !ok || query == "" {
		return mcp.NewToolResultError("missing query"), nil
	}

	// optional — empty string if not provided
	filterType, _ := args["filter_type"].(string)

	body, _ := json.Marshal(map[string]any{
		"query":       query,
		"top_k":       5,
		"filter_type": filterType,
	})

	resp, err := http.Post(RAG_URL+"/search/hybrid", "application/json", bytes.NewBuffer(body))
	if err != nil {
		return mcp.NewToolResultError(err.Error()), nil
	}
	defer resp.Body.Close()

	var result map[string]any
	json.NewDecoder(resp.Body).Decode(&result)

	return mcp.NewToolResultText(formatResults(result)), nil
}

func handleAsk(ctx context.Context, req mcp.CallToolRequest) (*mcp.CallToolResult, error) {
	args := req.Params.Arguments.(map[string]any)

	question, ok := args["question"].(string)
	if !ok || question == "" {
		return mcp.NewToolResultError("missing question"), nil
	}

	body, _ := json.Marshal(map[string]any{"query": question})
	resp, err := http.Post(RAG_URL+"/ask", "application/json", bytes.NewBuffer(body))
	if err != nil {
		return mcp.NewToolResultError(err.Error()), nil
	}
	defer resp.Body.Close()

	var result map[string]any
	json.NewDecoder(resp.Body).Decode(&result)

	answer := result["answer"].(string)
	sources := result["sources"]
	return mcp.NewToolResultText(fmt.Sprintf("%s\n\nSources: %v", answer, sources)), nil
}

func formatResults(result map[string]any) string {
	results, ok := result["results"].([]any)
	if !ok || len(results) == 0 {
		return "No results found."
	}

	var sb strings.Builder
	for i, r := range results {
		chunk := r.(map[string]any)
		text := chunk["text"].(string)
		score := chunk["score"].(float64)
		metadata := chunk["metadata"].(map[string]any)
		source := metadata["source"].(string)

		sb.WriteString(fmt.Sprintf("[%d] %s (score: %.4f)\n%s\n\n", i+1, source, score, text))
	}

	return sb.String()
}
