Find and manage files on your computer by typing plain English, fully offline.

| System | Download | Needs |
|---|---|---|
| Mac | `Finder-0.1.0-macOS-setup.zip` | Apple silicon, macOS 14+ |
| Windows | `Finder-0.1.0-Windows-setup.zip` | 64-bit Windows 10 or 11 |

**These are small setup downloads.** Unzip, double-click **Install Finder**, and it fetches Python, the libraries, Ollama and the AI models. The models are 4 to 38 GB, picked to suit your computer. Then double-click **Start Finder** and type `index` to scan your folders.

**What was tested**
- Both installers, from start to finish, on an Apple silicon Mac and on Windows, with the smallest set of models and no graphics card.
- Indexing a picture, a video and documents, then finding a document with a plain English request.
- Not tested: the medium and large models, and NVIDIA graphics cards.

The installers are not signed, so macOS and Windows show a warning the first time. The README explains how to get past it.
