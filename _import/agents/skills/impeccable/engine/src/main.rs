//! Local entry points for the vendored Impeccable release.
//! Deliberately separate from upstream's account-aware CLI and plugin dispatcher.
#[path = "../../cli/src/foundations/local.rs"]
mod foundations;

use impeccable_common::Io;
use impeccable_context as context;
use std::path::Path;

const USAGE: &str = "Impeccable (local edition)
  context [--target PATH]             Read project, design and surface context
  detect [OPTIONS] FILE|DIRECTORY     Scan local source or built HTML
  design-lookup QUERY                 Look up a design token or component
  design-compact                      Propose a compact design map
  critique-storage | audit-storage    Read and write local review history
  foundations [DIRECTORY]            Check project readiness on disk
  surface-brief | palette | ignores   Work with local design files and findings
  engine-probe                        Print the bundled engine version
";

fn project_context(args: &[String], io: &mut Io) -> i32 {
    let options = match context::target_args::parse_target_options(args, true) {
        Ok(options) => options,
        Err(message) => {
            io.err(&format!("{message}\n"));
            return 2;
        }
    };
    let ctx = context::context::load_context(&io.cwd.to_string_lossy(), &options, &io.env);
    if let Some(platform) = &ctx.platform {
        io.out(&format!("Platform: {platform}\n"));
    }
    io.out(ctx.product.as_deref().unwrap_or("No PRODUCT.md found."));
    io.out("\n");
    if let (Some(design), Some(path)) = (ctx.design, ctx.design_path) {
        if design.lines().count() > 100 {
            let base = Path::new(&path).parent().unwrap_or(&io.cwd);
            io.out(&context::design_map::map(&design, base, &path));
        } else {
            io.out(&design);
        }
        io.out("\n");
    }
    if let Some(brief) = ctx.surface_brief {
        io.out(&brief);
        io.out("\n");
    }
    0
}

fn run(args: &[String], io: &mut Io) -> i32 {
    let Some((verb, rest)) = args.split_first() else {
        io.out(USAGE);
        return 0;
    };
    match verb.as_str() {
        "--help" | "help" | "-h" => {
            io.out(USAGE);
            0
        }
        "engine-probe" | "--version" => {
            io.out(concat!(
                "impeccable-engine ",
                env!("CARGO_PKG_VERSION"),
                " (local)\n"
            ));
            0
        }
        "foundations" => {
            let root = rest.first().map(Path::new).unwrap_or(&io.cwd);
            if rest.len() > 1 || !root.is_dir() {
                io.err("Usage: foundations [local directory]\n");
                return 2;
            }
            let report = foundations::scan(root);
            for (item, state) in report.items {
                io.out(&format!("{item}: {}\n", state.as_str()));
            }
            for hit in report.secrets {
                io.out(&format!("{}:{}: {}\n", hit.file, hit.line, hit.kind));
            }
            if report.incomplete {
                io.err("Scan reached a file or size limit.\n");
            }
            0
        }
        "detect" => {
            if rest.iter().any(|arg| arg == "--help" || arg == "-h") {
                io.out("Usage: detect [OPTIONS] [local files or directories]\n  --list-rules [--json]     List available rules\n  --scope NAME              Limit findings to one domain\n  --changed                 Check local git changes\n  --json | --sarif | --github | --quiet\n  --no-config | --no-inline-ignores | --no-advisory | --report-unused-ignores\n  --before | --kept         Record or compare the wiring of local HTML\n");
                return 0;
            }
            if rest.iter().any(|arg| {
                let arg = arg.to_ascii_lowercase();
                arg.contains("://") || arg.starts_with("//") || arg.starts_with("--cdp")
            }) {
                io.err("Pass local source files, a directory or built HTML to detect.\n");
                return 2;
            }
            let html = impeccable_html::StaticHtmlEngine {
                static_rule_pack: None,
            };
            impeccable_detect::run_detect(
                rest,
                io,
                &impeccable_detect::Engines {
                    html: &html,
                    url: None,
                },
            )
        }
        "context" => project_context(rest, io),
        "design-lookup" => context::run_design_lookup(rest, io),
        "design-compact" => context::run_design_compact(rest, io),
        "critique-storage" => context::run_critique_storage(rest, io),
        "audit-storage" => context::run_audit_storage(rest, io),
        "surface-brief" => context::run_surface_brief(rest, io),
        "palette" => context::run_palette(rest, io),
        "ignores" => impeccable_detect::run_ignores(rest, io),
        _ => {
            io.err(&format!("Unknown local command: {verb}\n{USAGE}"));
            2
        }
    }
}

fn main() {
    // Local Git queries must also stay local in partially cloned repositories.
    std::env::set_var("GIT_ALLOW_PROTOCOL", "");
    std::env::set_var("GIT_NO_LAZY_FETCH", "1");
    let args: Vec<_> = std::env::args().skip(1).collect();
    std::process::exit(run(&args, &mut Io::stdio()));
}
