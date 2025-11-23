# AGI REAL Web Agent Competition Guide

## Overview

The REAL (Real-world Evaluation for AI Learning) benchmark is a competition where AI agents compete to complete web-based tasks across realistic website clones.

## Competition Structure

### Benchmark Details
- **Total Tasks**: 112 tasks across 11 website categories
- **Categories**: Gmail, Shopping (Omnizon), Travel booking, Social media, etc.
- **Current SOTA**: 49.1% success rate (WebRL with Llama-3.1-70B)
- **Best closed-source**: 41.1% (Claude-3.7-Sonnet-Thinking)
- **Our Target**: 55-70% success rate (beat SOTA)

### Our Configuration
- **Model**: Claude Opus 4.1 (`claude-opus-4-20250514`)
- **Agent**: Hierarchical Dual-Path Agent
- **MAX_STEPS**: 15 (cost-optimized)
- **Phase 1 Cost**: ~$7-9 (11 tasks)
- **Full Benchmark Cost**: ~$70-90 (112 tasks)

### Task Format
Each task consists of:
1. **Goal**: Natural language description (e.g., "How many unread emails are in the Inbox?")
2. **Website**: Realistic clone with functional UI
3. **Success Criteria**: Specific completion metric
4. **Max Steps**: 15 steps per task (configured)

## Scoring System

### How Tasks Are Scored

**Binary Reward:**
- ✅ **Success** (reward = 1.0): Task completed correctly
- ❌ **Failure** (reward = 0.0): Task not completed or incorrect answer

## Competition Tips

### Do's ✅
- **Start simple**: Fix bugs before adding features
- **Test incrementally**: Test on 1-2 tasks before full submission
- **Cache results**: Use `use_cache=True` for faster iteration
- **Analyze failures**: Learn from each failed task
- **Monitor costs**: Track API usage (OpenAI costs)

### Don'ts ❌
- **Don't submit too often**: Leaderboard has rate limits
- **Don't overtrain on one task**: Test broadly
- **Don't ignore efficiency**: Steps matter for tiebreaking
- **Don't skip error handling**: Robust code wins long-term
- **Don't forget to cache**: Saves time and money

## Cost Estimation

### API Costs (using Claude Opus 4.1)
- **Per Task**: ~$0.60-0.80 (15 steps, Opus 4.1 pricing)
- **Phase 1 Benchmark** (11 tasks): ~$7-9
- **Full Benchmark** (112 tasks): ~$70-90
- **Development** (multiple runs): Budget accordingly

### Cost Optimization Strategies
- **MAX_STEPS=15**: Reduced from 25 to save ~40% on costs
- Use caching to avoid re-running tasks
- Test on Phase 1 subset (11 tasks) first before full benchmark
- Monitor token usage in logs
- Consider Sonnet 3.7 for development ($0.15-0.25 per task)

## Resources

### Official Links
- **AGI Platform**: https://agi.ai/
- **Leaderboard**: https://agi.ai/leaderboard
- **Documentation**: Check AGI SDK docs
- **Community**: AGI Discord/Forum
