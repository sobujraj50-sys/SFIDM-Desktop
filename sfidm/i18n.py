"""Bangla / English text for the whole app."""

TEXT = {
    "all": ("সব", "All"),
    "active": ("চলমান", "Active"),
    "paused": ("বিরতি", "Paused"),
    "done": ("সম্পন্ন", "Done"),
    "failed_tab": ("ব্যর্থ", "Failed"),
    "add": ("+  নতুন ডাউনলোড", "+  New download"),
    "add_title": ("নতুন ডাউনলোড যোগ করুন", "Add new download"),
    "link": ("লিংক (URL) — প্রতি লাইনে একটি", "Link (URL) — one per line"),
    "filename": ("ফাইলের নাম (ঐচ্ছিক)", "File name (optional)"),
    "quality": ("ভিডিও কোয়ালিটি", "Video quality"),
    "q_best": ("সেরা (Best)", "Best"),
    "q_mp3": ("শুধু অডিও (MP3)", "Audio only (MP3)"),
    "start_now": ("এখনই শুরু", "Start now"),
    "start_later": ("পরে শুরু (সময়):", "Start later at:"),
    "start": ("ডাউনলোড শুরু", "Start download"),
    "cancel": ("বাতিল", "Cancel"),
    "save": ("সেভ", "Save"),
    "empty": ("কোনো ডাউনলোড নেই।\n'+ নতুন ডাউনলোড' চাপুন বা কোনো লিংক কপি করুন।",
              "No downloads yet.\nClick '+ New download' or just copy a link."),
    "st_queued": ("অপেক্ষায়", "Queued"),
    "st_scheduled": ("নির্ধারিত", "Scheduled"),
    "st_downloading": ("চলছে", "Downloading"),
    "st_paused": ("বিরতি", "Paused"),
    "st_completed": ("সম্পন্ন হয়েছে", "Completed"),
    "st_failed": ("ব্যর্থ হয়েছে", "Failed"),
    "left": ("বাকি", "left"),
    "threads": ("থ্রেড", "threads"),
    "running": ("টি চলছে", " running"),
    "settings": ("সেটিংস", "Settings"),
    "folder": ("ডাউনলোড ফোল্ডার", "Download folder"),
    "browse": ("বেছে নিন…", "Browse…"),
    "set_threads": ("প্রতি ফাইলে থ্রেড (অংশ)", "Threads (parts) per file"),
    "set_parallel": ("একসাথে কয়টি ডাউনলোড", "Downloads at the same time"),
    "set_speed": ("স্পিড লিমিট", "Speed limit"),
    "unlimited": ("আনলিমিটেড", "Unlimited"),
    "set_clip": ("লিংক কপি করলে নিজে থেকে ধরবে", "Catch links I copy"),
    "set_quality": ("ডিফল্ট ভিডিও কোয়ালিটি", "Default video quality"),
    "theme": ("থিম", "Theme"),
    "language": ("ভাষা", "Language"),
    "engine": ("ভিডিও ইঞ্জিন", "Video engine"),
    "engine_missing": ("পাওয়া যায়নি", "not found"),
    "ffmpeg": ("FFmpeg", "FFmpeg"),
    "ok": ("আছে ✓", "found ✓"),
    "open": ("ফাইল খুলুন", "Open file"),
    "open_folder": ("ফোল্ডারে দেখান", "Show in folder"),
    "copy_link": ("লিংক কপি করুন", "Copy link"),
    "retry": ("আবার চেষ্টা", "Retry"),
    "remove": ("তালিকা থেকে সরান", "Remove from list"),
    "delete_file": ("ফাইলসহ মুছে ফেলুন", "Delete with file"),
    "show_error": ("এরর দেখুন", "Show error"),
    "pause_all": ("সব বিরতি", "Pause all"),
    "resume_all": ("সব চালু", "Resume all"),
    "clear_done": ("সম্পন্নগুলো সরান", "Clear completed"),
    "clip_found": ("কপি করা লিংক পাওয়া গেছে:", "Copied link found:"),
    "download": ("ডাউনলোড", "Download"),
    "dismiss": ("না", "No"),
    "search": ("খুঁজুন…", "Search…"),
    "bad_time": ("সময় HH:MM আকারে দিন (যেমন 23:30)", "Enter time as HH:MM (e.g. 23:30)"),
    "no_link": ("অন্তত একটি লিংক দিন", "Enter at least one link"),
    "error": ("এরর", "Error"),
    "confirm_delete": ("ফাইলটি ডিস্ক থেকেও মুছে যাবে। নিশ্চিত?", "The file will also be deleted from disk. Sure?"),
    "at": ("শুরু হবে", "starts at"),
    "about": ("SFIDM Desktop — দ্রুত মাল্টি-থ্রেড ডাউনলোড ম্যানেজার", "SFIDM Desktop — fast multi-threaded download manager"),
}


class Lang:
    def __init__(self, code="bn"):
        self.code = code

    def __call__(self, key):
        pair = TEXT.get(key)
        if not pair:
            return key
        return pair[0] if self.code == "bn" else pair[1]

    def num(self, s):
        if self.code != "bn":
            return s
        return str(s).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
