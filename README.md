# Locus

Make your own places for [Locus](https://enterlocus.com/) on Apple Vision Pro.

## Make a Room from one picture

**You need:** a Mac with Apple Silicon and macOS 27 or later, an AI coding agent such as Claude Code or Codex, and one picture. Add [Locus on Apple Vision Pro](https://apps.apple.com/app/id6802168265) to step inside.

1. Install Locus Studio to preview your Room and Blender to model it:

   ```bash
   brew install --cask blender enterlocus/tap/locus-studio
   ```

   No Homebrew? Download [Locus Studio (.dmg)](https://enterlocus.com/locus-studio/) and [Blender](https://www.blender.org/download/). Already have one of them? Leave it out of the command.

   The package checks also need Apple's command line tools. Skip this if you have Xcode:

   ```bash
   xcode-select --install
   ```

2. [Connect your agent to Studio over MCP](https://enterlocus.com/locus-studio/#agents). Open Studio, choose **Agent Setup…** and run the command in Terminal.

3. Get this repo and open the folder in your agent:

   ```bash
   git clone https://github.com/EnterLocus/locus-support.git
   ```

4. Attach your picture and say:

   > Build this as a Locus Room with the build-original-locus-room skill in `.agents/skills`. Check every seat in Studio and show me what you made.

Your agent does the rest. [Pair Apple Vision Pro](https://enterlocus.com/locus-studio/#pair-vision-pro) to step inside.

No picture yet? Generate one with any image tool, or use a photo or sketch. [How to choose a good one](.agents/skills/build-original-locus-room/references/concept-and-brief.md).

## Go deeper

- [Make a Room](https://enterlocus.com/make-a-room/), [a View](https://enterlocus.com/make-a-view/) or [a Scene](https://enterlocus.com/make-a-scene/)
- [Free examples](https://enterlocus.com/gallery/?examples)
- [Connect any agent over MCP](https://enterlocus.com/locus-studio/#agents), [run several at once](https://enterlocus.com/locus-studio/#several-agents) and [follow them live](https://enterlocus.com/locus-studio/#follow)
- [Studio MCP and CLI guide](docs/studio-agent-preview.md)
- [Tools and formats](docs/authoring-tools.md), including experimental features
- [All tutorials](https://enterlocus.com/tutorials/)

## Get help

- [Community](https://www.reddit.com/r/EnterLocus/): Share creations, ask questions
- [Ideas and technical discussion](https://github.com/EnterLocus/locus-support/discussions)
- [Report a bug](https://github.com/EnterLocus/locus-support/issues/new?template=bug.yml)
- Private or security reports: support@enterlocus.com

## About this repo

It also hosts [enterlocus.com](https://enterlocus.com/) ([maintenance guide](docs/site-maintenance.md)).
The Locus app lives in a private repository. This repo does **not** publish or license the app source.
Licenses vary by path: see [LICENSE.md](LICENSE.md) and [asset rights](https://enterlocus.com/asset-rights/).
