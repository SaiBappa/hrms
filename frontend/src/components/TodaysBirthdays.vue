<template>
	<div v-if="birthdays.data?.length" class="flex flex-col gap-3 w-full">
		<div class="text-lg text-gray-800 font-bold">{{ __("Today's Birthdays") }} 🎂</div>
		<div class="flex flex-col bg-white rounded">
			<div
				v-for="person in birthdays.data"
				:key="person.name"
				class="flex flex-row items-center gap-3 p-4 border-b last:border-b-0"
			>
				<Avatar :label="person.employee_name" :image="person.image" size="lg" />
				<div class="flex flex-col">
					<div class="text-base font-semibold text-gray-800">{{ person.employee_name }}</div>
					<div class="text-sm text-gray-500">
						{{ __("Wish them a happy birthday! 🎉") }}
					</div>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { inject } from "vue"
import { Avatar, createResource } from "frappe-ui"

const __ = inject("$translate")

const birthdays = createResource({
	url: "hrms.api.get_todays_birthdays",
	auto: true,
	cache: "hrms:todays_birthdays",
})
</script>
