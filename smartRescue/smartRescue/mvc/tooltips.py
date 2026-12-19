"""Tooltips for our widgets."""

TOOLTIPS = {
    "settings": "Click to toggle show / hide the settings section",
    "save": "Click to save the log output to disk.",
    "erase": "Click to flush the log output.",
    "process": "Click to process all working files in the 'process' folder "
               "using all selected steps.",
    "logging": "Set the verbosity level for when processing the steps.",
    "ignore": "Ignore all files in the 'process' folder from processing "
              "when they contain this prefix.",
    "overwrite": "When enabled, smartRescue will process all steps directly "
                 "on the working files in the 'process' folder, thus "
                 "overwrite them. When not enabled, smartRescue will create "
                 "a versioned backup file and operate on this file. Keeping "
                 "this disabled is recommended to make quicker tests.",
    "report": "When enabled, create a log file in the process folder that "
              "indicates all steps being done to produce the rescue file. "
              "The content includes all information of the logging output "
              "of the smartRescue main window.",
    "nuke_root": "Set the root directory of your Nuke installation to use. "
                 "smartRescue will automatically find the Nuke executable "
                 "inside this Nuke root directory.",
    "test_nuke_root": "Test to see if smartRescue finds your Nuke executable."
}
