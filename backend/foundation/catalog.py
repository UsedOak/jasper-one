"""Business configuration defaults exposed by the application, never inferred from legacy text."""

SOURCES = [
    "Unrecorded",
    "Existing customer referral",
    "Personal or professional referral",
    "Business website",
    "Google / online search",
    "Social media",
    "Advertising",
    "Direct contact",
    "Networking / community event",
    "Returning customer",
    "Other",
]
TYPES = ["General equipment", "Desktop computer", "Laptop computer", "Server"]
COMPONENTS = {
    "Processor": ["manufacturer", "model", "quantity"],
    "Memory": ["capacityGB", "type", "speedMT", "modules"],
    "Storage": ["type", "manufacturer", "model", "capacityGB"],
    "Graphics": ["manufacturer", "model", "memoryGB"],
    "Motherboard": ["manufacturer", "model"],
    "Operating system": ["name", "edition", "version"],
}
LIMITS = {
    "capacityGB": 100000000,
    "memoryGB": 100000,
    "quantity": 4096,
    "modules": 4096,
    "speedMT": 1000000,
}
