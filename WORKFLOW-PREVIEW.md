# OmniDesk workflow preview

OmniDesk runs locally. Give the Chief AI Officer a request in your own words, or let the scheduler pick up work that's due. This diagram shows how requests move through the app and where you review the results.

```mermaid
flowchart TD
    owner["Owner asks the Chief"]
    scheduler["Local scheduler finds work due"]
    chief["Chief AI Officer identifies the task and company"]
    queue["Local agent work queue"]
    leads["Discover leads and research public sources"]
    proposals["Save lead reports and proposal drafts"]
    seo["Run technical SEO checks"]
    report["Save the SEO report and proposed changes"]
    content["Write the post or Reel script and caption"]
    render["Prepare the image or render the Reel video"]
    manager{"Marketing Chief Manager approves this version?"}
    revise["Revise the draft or resolve missing media"]
    preview["Owner opens the preview and reviews the draft"]
    approval{"Owner approves this version?"}
    hold["Hold for review or revision"]
    publish{"Publishing checks pass and account is connected?"}
    sent["Publish through the connected account"]
    blocked["Keep the draft and show the publishing blocker"]
    history["OmniDesk records work, results, and errors"]

    owner --> chief --> queue
    scheduler --> queue
    queue --> leads --> proposals --> history
    queue --> seo --> report --> history
    queue --> content --> render --> manager
    manager -->|Revise| revise --> content
    manager -->|Approve| preview --> approval
    approval -->|Hold| hold
    approval -->|Approve| publish
    publish -->|Yes| sent --> history
    publish -->|Blocked| blocked --> history

    classDef input fill:#dceaff,stroke:#2864a5,color:#152843
    classDef review fill:#fff1c8,stroke:#9b6700,color:#392900
    classDef result fill:#d8f5e7,stroke:#187b57,color:#10382c
    class owner,scheduler,chief,queue input
    class manager,approval,publish review
    class proposals,report,sent,history result
```

## Walk through a Reel

1. Ask the Chief to draft an Instagram Reel for an active company. The marketing agents prepare the script, caption, and media.
2. The Marketing Chief Manager reviews the draft. In Marketing, open the content item's **Open preview** to inspect the post or play the rendered Reel.
3. Approve the version you reviewed. Publishing also requires a connected account and valid media. Content edits invalidate earlier approvals.

The diagram is a static preview of the workflow. Live task status and actual media previews are available in the running OmniDesk app.

[Chief routing](chief.py) · [Marketing review and approvals](marketing.py) · [Publishing checks](social_publish.py) · [Lead discovery](discovery.py) · [Proposal drafts](proposals.py)
