from dataclasses import dataclass


@dataclass(frozen=True)
class PollDefinition:
    """Static definition of an anonymous campus poll question."""

    id: int
    category: str
    question: str
    option_a: str
    option_b: str


POLLS: tuple[PollDefinition, ...] = (
    # 1. Ultimate face-offs
    PollDefinition(1, "Ultimate face-offs", "Messi or Ronaldo?", "Messi 🐐", "Ronaldo 🚀"),
    PollDefinition(2, "Ultimate face-offs", "Kacchi or Biryani?", "Kacchi 🍖", "Biryani 🍗"),
    PollDefinition(3, "Ultimate face-offs", "Argentina or Brazil?", "Argentina 🇦🇷", "Brazil 🇧🇷"),
    PollDefinition(4, "Ultimate face-offs", "Real Madrid or Barcelona?", "Madrid ⚪", "Barca 🔵🔴"),
    PollDefinition(5, "Ultimate face-offs", "Fuchka or Chotpoti?", "Fuchka", "Chotpoti"),
    PollDefinition(6, "Ultimate face-offs", "Tea or Coffee?", "Tea ☕", "Coffee 🧋"),
    PollDefinition(7, "Ultimate face-offs", "Beef or Mutton?", "Beef 🥩", "Mutton 🍖"),
    PollDefinition(8, "Ultimate face-offs", "Cricket or Football?", "Cricket 🏏", "Football ⚽"),
    # 2. Love, crush & relationships
    PollDefinition(9, "❤️ Love, crush & relationships", "Love marriage or arranged marriage?", "Love ❤️", "Arranged 💍"),
    PollDefinition(10, "❤️ Love, crush & relationships", "Looks or personality?", "Looks 😎", "Personality 🧠"),
    PollDefinition(11, "❤️ Love, crush & relationships", "First love or true love?", "First love", "True love"),
    PollDefinition(12, "❤️ Love, crush & relationships", "Would you date your best friend?", "Yes ❤️", "Never 💀"),
    PollDefinition(13, "❤️ Love, crush & relationships", "Long-distance relationship?", "Worth it ❤️", "Not worth it 💔"),
    PollDefinition(14, "❤️ Love, crush & relationships", "Who should confess first?", "Boys", "Girls"),
    PollDefinition(15, "❤️ Love, crush & relationships", "Can exes be friends?", "Absolutely", "Never"),
    PollDefinition(16, "❤️ Love, crush & relationships", "One loyal partner or multiple options?", "One loyal partner", "Keep options open"),
    # 3. University & campus life
    PollDefinition(17, "🎓 University & campus life", "CGPA or skills?", "CGPA 📚", "Skills 💻"),
    PollDefinition(18, "🎓 University & campus life", "Hostel life or home life?", "Hostel 🏠", "Home 🏡"),
    PollDefinition(19, "🎓 University & campus life", "Class attendance or self-study?", "Attendance 🪑", "Self-study 📖"),
    PollDefinition(20, "🎓 University & campus life", "Group study or solo study?", "Group 👥", "Solo 🧑"),
    PollDefinition(21, "🎓 University & campus life", "Morning class or afternoon class?", "Morning 🌅", "Afternoon ☀️"),
    PollDefinition(22, "🎓 University & campus life", "Programming or web development?", "CP 💻", "Web Dev 🌐"),
    PollDefinition(23, "🎓 University & campus life", "University relationship or single life?", "Relationship ❤️", "Single 😎"),
    PollDefinition(24, "🎓 University & campus life", "Government job or private job?", "Government 🏛️", "Private 🏢"),
    # 4. Spicy & controversial debates
    PollDefinition(25, "🌶️ Spicy & controversial debates", "Awami League or BNP?", "Awami League", "BNP"),
    PollDefinition(26, "🌶️ Spicy & controversial debates", "Should student politics exist on campus?", "Yes", "No"),
    PollDefinition(27, "🌶️ Spicy & controversial debates", "Is attendance more important than learning?", "Yes", "No"),
    PollDefinition(28, "🌶️ Spicy & controversial debates", "Can money buy happiness?", "Yes 💰", "No ❤️"),
    PollDefinition(29, "🌶️ Spicy & controversial debates", "Is social media ruining relationships?", "Yes", "No"),
    PollDefinition(30, "🌶️ Spicy & controversial debates", "Is university love mostly temporary?", "Yes 💔", "No ❤️"),
    PollDefinition(31, "🌶️ Spicy & controversial debates", "Should exams be open-book?", "Yes 📖", "No ✍️"),
    PollDefinition(32, "🌶️ Spicy & controversial debates", "Is CGPA overrated?", "Absolutely", "Not at all"),
    # 5. Fun, relatable & random
    PollDefinition(33, "😂 Fun, relatable & random", "Sleep or attend class?", "Sleep 😴", "Class 📚"),
    PollDefinition(34, "😂 Fun, relatable & random", "1 AM hunger or 1 AM overthinking?", "Hunger 🍔", "Overthinking 🧠"),
    PollDefinition(35, "😂 Fun, relatable & random", "Facebook or Instagram?", "Facebook", "Instagram"),
    PollDefinition(36, "😂 Fun, relatable & random", "Rainy day or winter morning?", "Rain 🌧️", "Winter ❄️"),
    PollDefinition(37, "😂 Fun, relatable & random", "Unlimited money or unlimited free time?", "Money 💸", "Free time ⏳"),
    PollDefinition(38, "😂 Fun, relatable & random", "Read receipts on or off?", "On 👀", "Off 🫥"),
    PollDefinition(39, "😂 Fun, relatable & random", "Delete social media or delete gaming?", "Social media", "Gaming"),
    PollDefinition(40, "😂 Fun, relatable & random", "One month without internet or one month without friends?", "No internet 📵", "No friends 🥲"),
)

POLL_BY_ID: dict[int, PollDefinition] = {poll.id: poll for poll in POLLS}
